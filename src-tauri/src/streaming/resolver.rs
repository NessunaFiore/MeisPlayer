//! Cada vídeo se pide por la vía rápida y, si falla, con yt-dlp.
//! Cadena de respaldo: el vídeo de la pista, YouTube Music y por último YouTube.

use std::collections::HashMap;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex, PoisonError};
use std::time::{SystemTime, UNIX_EPOCH};

use async_trait::async_trait;
use rusqlite::{params, OptionalExtension};
use tokio::sync::{Mutex as AsyncMutex, Semaphore};

use super::direct::Direct;
use super::source::{AudioSource, Origin, Upstream};
use super::sources::{YouTube, YouTubeMusic};
use crate::db::Db;
use crate::error::{AppError, AppResult};
use crate::innertube::Client;
use crate::model::{Track, TrackRef};
use crate::session::SessionManager;
use crate::ytdlp::{Info, YtDlp};

/// Margen antes de la caducidad para no usar una URL a punto de morir.
const EXPIRY_MARGIN_S: u64 = 120;

pub struct Resolver {
    direct: Direct,
    /// Veces seguidas que se rechazó el audio de una pista ya resuelta.
    rejected: Mutex<HashMap<String, u32>>,
    ytdlp: Arc<YtDlp>,
    session: Arc<SessionManager>,
    music: YouTubeMusic,
    youtube: YouTube,
    db: Db,
    urls: Mutex<HashMap<String, Upstream>>,
    /// Una sola resolución por pista: un clic se suma a la preparación en curso.
    pending: Mutex<HashMap<String, Arc<AsyncMutex<()>>>>,
    speculative: Semaphore,
    pub music_enabled: AtomicBool,
}

impl Resolver {
    pub fn new(
        ytdlp: Arc<YtDlp>,
        client: Arc<Client>,
        session: Arc<SessionManager>,
        db: Db,
        music_enabled: bool,
    ) -> Self {
        Self {
            direct: Direct::default(),
            rejected: Mutex::default(),
            music: YouTubeMusic(client),
            youtube: YouTube(ytdlp.clone()),
            ytdlp,
            session,
            db,
            urls: Mutex::new(HashMap::new()),
            pending: Mutex::new(HashMap::new()),
            speculative: Semaphore::new(1),
            music_enabled: AtomicBool::new(music_enabled),
        }
    }

    fn cached(&self, id: &str) -> Option<Upstream> {
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |t| t.as_secs());
        let urls = self.urls.lock().unwrap_or_else(PoisonError::into_inner);
        urls.get(id)
            .filter(|u| u.expires_at.is_some_and(|at| at > now + EXPIRY_MARGIN_S))
            .cloned()
    }

    /// Adelanta la URL de una pista que probablemente se vaya a pedir. Si ya hay
    /// otra preparándose, no hace nada: nunca se lanzan varias a la vez.
    pub async fn warm(&self, track: &Track) -> AppResult<()> {
        let Ok(_permit) = self.speculative.try_acquire() else {
            return Ok(());
        };
        self.resolve(track, false).await.map(drop)
    }

    fn turn(&self, id: &str) -> Arc<AsyncMutex<()>> {
        let mut pending = self.pending.lock().unwrap_or_else(PoisonError::into_inner);
        pending.entry(id.to_owned()).or_default().clone()
    }

    /// Cuenta los rechazos seguidos. El primero estrena identidad; con más, solo yt-dlp.
    fn note_rejection(&self, id: &str, force: bool) -> bool {
        let mut rejected = self.rejected.lock().unwrap_or_else(PoisonError::into_inner);
        if !force {
            rejected.remove(id);
            return true;
        }
        self.direct.drop_identity();
        let times = rejected.entry(id.to_owned()).or_default();
        *times += 1;
        *times == 1
    }

    async fn resolve_video(&self, video_id: &str, direct: bool) -> AppResult<Upstream> {
        if direct && self.direct.available() {
            match self.direct.resolve(video_id).await {
                Ok(upstream) => return Ok(upstream),
                Err(error) => tracing::info!(%error, "vía rápida fallida; se usa yt-dlp"),
            }
        }
        let host = if self.music_enabled.load(Ordering::Relaxed) {
            "music.youtube.com"
        } else {
            "www.youtube.com"
        };
        let info = self
            .info(&format!("https://{host}/watch?v={video_id}"))
            .await?;
        Ok(Upstream {
            mime: info.mime().to_owned(),
            expires_at: info.expires_at(),
            headers: info.http_headers.clone().into_iter().collect(),
            url: info.url,
        })
    }

    /// Primero sin cuenta; las cookies solo si el origen las exige.
    async fn info(&self, url: &str) -> AppResult<Info> {
        let error = match self.ytdlp.info(url, None).await {
            Err(error @ (AppError::AuthRequired | AppError::AgeRestricted)) => error,
            other => return other,
        };
        let Some(cookies) = self.session.cookie_file()? else {
            return Err(error);
        };
        let result = self.ytdlp.info(url, Some(cookies.path())).await;
        if matches!(result, Err(AppError::AuthRequired)) {
            self.session.mark_expired();
        }
        result
    }

    async fn saved_match(&self, id: String) -> AppResult<Option<String>> {
        self.db
            .call(move |c| {
                Ok(c.query_row(
                    "SELECT video_id FROM source_matches WHERE query_key = ?1",
                    [id],
                    |r| r.get(0),
                )
                .optional()?)
            })
            .await
    }

    async fn save_match(&self, id: String, video_id: String) -> AppResult<()> {
        self.db
            .call(move |c| {
                c.execute(
                    "INSERT OR REPLACE INTO source_matches VALUES(?1, ?2, unixepoch())",
                    params![id, video_id],
                )?;
                Ok(())
            })
            .await
    }

    async fn find(&self, track: &Track, direct: bool) -> AppResult<Upstream> {
        let TrackRef::Stream { video_id } = &track.source else {
            return Err(AppError::InvalidInput("la pista es local"));
        };
        let preferred = self.saved_match(track.id.clone()).await?;
        let first = preferred.unwrap_or_else(|| video_id.clone());
        let mut failure = match self.resolve_video(&first, direct).await {
            Ok(upstream) => return Ok(upstream),
            Err(error) => error,
        };
        tracing::warn!(error = %failure, "fuente principal fallida; se prueban alternativas");
        let mut sources: Vec<&dyn AudioSource> = vec![&self.youtube];
        if self.music_enabled.load(Ordering::Relaxed) {
            sources.insert(0, &self.music);
        }
        for source in sources {
            let candidates = match source.candidates(track).await {
                Ok(list) => list,
                Err(error) => {
                    failure = error;
                    continue;
                }
            };
            for id in candidates.into_iter().filter(|id| *id != first).take(2) {
                match self.resolve_video(&id, direct).await {
                    Ok(upstream) => {
                        self.save_match(track.id.clone(), id).await?;
                        return Ok(upstream);
                    }
                    Err(error) => failure = error,
                }
            }
        }
        Err(failure)
    }
}

#[async_trait]
impl Origin for Resolver {
    async fn resolve(&self, track: &Track, force: bool) -> AppResult<Upstream> {
        let turn = self.turn(&track.id);
        let _turn = turn.lock().await;
        let direct = self.note_rejection(&track.id, force);
        if !force {
            if let Some(upstream) = self.cached(&track.id) {
                return Ok(upstream);
            }
        }
        let upstream = self.find(track, direct).await?;
        self.urls
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .insert(track.id.clone(), upstream.clone());
        Ok(upstream)
    }
}
