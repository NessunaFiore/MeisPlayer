//! Proxy HTTP local: todo el audio que oye la aplicación pasa por aquí.

mod download;
mod file;
mod handler;
mod local;
mod range;
mod reader;
mod server;

use std::borrow::Cow;
use std::collections::HashMap;
use std::sync::{Arc, Mutex, PoisonError};

use sha1::{Digest, Sha1};

use self::download::Download;
use super::source::Origin;
use crate::cache::AudioCache;
use crate::downloader::SavedFiles;
use crate::error::AppResult;
use crate::model::{Track, TrackRef};

/// Tamaño de cada petición al origen: los trozos grandes se ralentizan.
const CHUNK: u64 = 8 * 1024 * 1024;

pub struct Media {
    pub(super) cache: Arc<AudioCache>,
    pub(super) origin: Arc<dyn Origin>,
    pub(super) http: reqwest::Client,
    pub(super) chunk: u64,
    saved: Arc<SavedFiles>,
    registry: Mutex<HashMap<String, Track>>,
    downloads: Mutex<HashMap<String, Arc<Download>>>,
    errors: Mutex<HashMap<String, &'static str>>,
    pub(super) converting: tokio::sync::Mutex<()>,
    token: String,
    address: String,
}

pub(super) fn lock<T>(mutex: &Mutex<T>) -> std::sync::MutexGuard<'_, T> {
    mutex.lock().unwrap_or_else(PoisonError::into_inner)
}

/// Clave estable y segura como nombre de archivo.
pub fn track_key(track: &Track) -> String {
    let seed = match &track.source {
        TrackRef::Stream { video_id } => format!("s:{video_id}"),
        TrackRef::Local { path } => {
            let changed = std::fs::metadata(path)
                .and_then(|m| m.modified())
                .ok()
                .and_then(|t| t.duration_since(std::time::UNIX_EPOCH).ok())
                .map_or(0, |d| d.as_secs());
            format!("l:{path}:{changed}")
        }
    };
    Sha1::digest(seed.as_bytes())
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect()
}

impl Media {
    /// Abre el puerto en 127.0.0.1 y empieza a servir.
    pub async fn start(
        cache: Arc<AudioCache>,
        origin: Arc<dyn Origin>,
        http: reqwest::Client,
        saved: Arc<SavedFiles>,
    ) -> AppResult<Arc<Self>> {
        Self::with_chunk(cache, origin, http, saved, CHUNK).await
    }

    async fn with_chunk(
        cache: Arc<AudioCache>,
        origin: Arc<dyn Origin>,
        http: reqwest::Client,
        saved: Arc<SavedFiles>,
        chunk: u64,
    ) -> AppResult<Arc<Self>> {
        let listener = server::bind().await?;
        let media = Arc::new(Self {
            cache,
            origin,
            http,
            chunk,
            saved,
            registry: Mutex::default(),
            downloads: Mutex::default(),
            errors: Mutex::default(),
            converting: tokio::sync::Mutex::new(()),
            token: server::token()?,
            address: listener.local_addr()?.to_string(),
        });
        server::serve(listener, media.clone());
        Ok(media)
    }

    pub(super) fn address(&self) -> &str {
        &self.address
    }

    pub(super) fn token(&self) -> &str {
        &self.token
    }

    /// Una canción en línea ya descargada suena desde su archivo.
    fn playable<'a>(&self, track: &'a Track) -> Cow<'a, Track> {
        let TrackRef::Stream { video_id } = &track.source else {
            return Cow::Borrowed(track);
        };
        match self.saved.get(video_id) {
            None => Cow::Borrowed(track),
            Some(path) => Cow::Owned(Track {
                source: TrackRef::Local {
                    path: path.to_string_lossy().into_owned(),
                },
                ..track.clone()
            }),
        }
    }

    /// Autoriza una pista y devuelve su URL local.
    pub fn register(&self, track: &Track) -> String {
        let track = &*self.playable(track);
        let key = track_key(track);
        lock(&self.errors).remove(&key);
        lock(&self.registry).insert(key.clone(), track.clone());
        format!("http://{}/{}/a/{key}", self.address, self.token)
    }

    pub(super) fn track(&self, key: &str) -> Option<Track> {
        lock(&self.registry).get(key).cloned()
    }

    /// Motivo del último fallo al servir esta pista.
    pub fn error_for(&self, track: &Track) -> Option<&'static str> {
        lock(&self.errors)
            .get(&track_key(&self.playable(track)))
            .copied()
    }

    pub(super) fn set_error(&self, key: &str, code: &'static str) {
        lock(&self.errors).insert(key.to_owned(), code);
    }

    /// Claves que la caché no debe expulsar.
    pub fn pinned(&self) -> Vec<String> {
        lock(&self.downloads).keys().cloned().collect()
    }

    /// Descarga por adelantado una pista remota que aún no está en caché.
    pub async fn prefetch(self: &Arc<Self>, track: &Track) -> AppResult<()> {
        let track = &*self.playable(track);
        if matches!(track.source, TrackRef::Stream { .. }) {
            let key = track_key(track);
            if self.cache.get(&key).await?.is_none() {
                self.download(&key, track);
            }
        }
        Ok(())
    }

    /// Un único escritor por pista.
    pub(super) fn download(self: &Arc<Self>, key: &str, track: &Track) -> Arc<Download> {
        let mut downloads = lock(&self.downloads);
        if let Some(active) = downloads.get(key) {
            return active.clone();
        }
        let download = Arc::new(Download::new());
        downloads.insert(key.to_owned(), download.clone());
        download::spawn(
            self.clone(),
            key.to_owned(),
            track.clone(),
            download.clone(),
        );
        download
    }

    pub(super) fn finished(&self, key: &str) {
        lock(&self.downloads).remove(key);
    }
}

#[cfg(test)]
mod tests;
