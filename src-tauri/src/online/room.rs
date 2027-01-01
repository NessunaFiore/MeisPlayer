//! La party online vista desde la interfaz: crear, entrar, pedir y salir.

use std::sync::atomic::Ordering;
use std::sync::{Arc, Mutex, PoisonError};

use serde::{Deserialize, Serialize};
use tokio::sync::mpsc;
use tokio::task::JoinHandle;
use ts_rs::TS;

use super::protocol::{Request, RoomState};
use super::{session, socket};
use crate::error::{AppError, AppResult};
use crate::events::EventSink;
use crate::link::{random_code, web_qr, Finder};
use crate::player::{Controller, PlayerService};

/// Cómo te ven los demás.
#[derive(Debug, Clone, Serialize, Deserialize, TS)]
#[ts(export)]
pub struct Me {
    pub name: String,
    pub photo: Option<String>,
}

#[derive(Debug, Clone, Default, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct OnlineStatus {
    /// Código para invitar; vacío si no estás en ninguna.
    pub code: Option<String>,
    pub qr: Option<Vec<String>>,
    /// Tu id en la sala.
    pub me: Option<String>,
    pub host: bool,
    /// Falso mientras se reconecta.
    pub connected: bool,
    pub room: Option<RoomState>,
}

struct Open {
    status: OnlineStatus,
    requests: mpsc::Sender<Request>,
    task: Option<JoinHandle<()>>,
}

pub struct Online {
    open: Mutex<Option<Open>>,
    switching: tokio::sync::Mutex<()>,
    pub(super) http: reqwest::Client,
    pub(super) finder: Finder,
    pub(super) player: Arc<PlayerService>,
    sink: Arc<dyn EventSink>,
}

impl Online {
    pub fn new(
        finder: Finder,
        player: Arc<PlayerService>,
        sink: Arc<dyn EventSink>,
    ) -> AppResult<Arc<Self>> {
        Ok(Arc::new(Self {
            open: Mutex::new(None),
            switching: tokio::sync::Mutex::new(()),
            http: socket::client()?,
            finder,
            player,
            sink,
        }))
    }

    fn lock(&self) -> std::sync::MutexGuard<'_, Option<Open>> {
        self.open.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn status(&self) -> OnlineStatus {
        self.lock()
            .as_ref()
            .map(|open| open.status.clone())
            .unwrap_or_default()
    }

    /// Crea una sala con lo que está sonando aquí.
    pub async fn create(self: &Arc<Self>, me: Me) -> AppResult<()> {
        let _turn = self.switching.lock().await;
        if self.lock().is_some() {
            return Ok(());
        }
        let room = socket::create(&self.http).await?;
        self.enter(room.code, Some(room.host_key), me).await
    }

    pub async fn join(self: &Arc<Self>, code: &str, me: Me) -> AppResult<()> {
        let _turn = self.switching.lock().await;
        if self.lock().is_some() {
            return Ok(());
        }
        let code = clean_code(code).ok_or(AppError::NotFound)?;
        self.enter(code, None, me).await
    }

    async fn enter(self: &Arc<Self>, code: String, host: Option<String>, me: Me) -> AppResult<()> {
        let seeds = self.local_seeds().await;
        let ticket = session::Ticket {
            join: session::Join::new(random_code::<24>()?, me, seeds, host.clone()),
            code: code.clone(),
        };
        // La primera conexión se espera: así un código malo da error aquí mismo.
        let socket = match session::connect(&self.http, &ticket).await {
            Err(AppError::Network(_)) => session::connect(&self.http, &ticket).await?,
            other => other?,
        };
        let (requests, inbox) = mpsc::channel(32);
        *self.lock() = Some(Open {
            status: OnlineStatus {
                qr: web_qr(&format!("MEISPARTY:{code}")),
                code: Some(code),
                host: host.is_some(),
                connected: true,
                ..OnlineStatus::default()
            },
            requests,
            task: None,
        });
        self.player.in_room.store(true, Ordering::Relaxed);
        self.player.apply(Controller::drop_suggestions);
        self.notify();
        let task = tokio::spawn(session::run(self.clone(), ticket, socket, inbox));
        if let Some(open) = self.lock().as_mut() {
            open.task = Some(task);
        }
        Ok(())
    }

    /// Hasta 3 ids de YouTube recientes (cola actual o historial) para recomendaciones conjuntas.
    async fn local_seeds(&self) -> Vec<String> {
        let mut seeds = Vec::with_capacity(3);
        let from_queue = self.player.read(|c| {
            c.snapshot()
                .items
                .into_iter()
                .filter_map(|i| match i.track.source {
                    crate::model::TrackRef::Stream { video_id } => Some(video_id),
                    crate::model::TrackRef::Local { .. } => None,
                })
                .collect::<Vec<_>>()
        });
        for id in from_queue {
            if is_yt_id(&id) && !seeds.contains(&id) {
                seeds.push(id);
                if seeds.len() >= 3 {
                    return seeds;
                }
            }
        }
        let recent = self
            .finder
            .db
            .call(|c| crate::history::recent_tracks(c, 20))
            .await
            .unwrap_or_default();
        for track in recent {
            if let crate::model::TrackRef::Stream { video_id } = track.source {
                if is_yt_id(&video_id) && !seeds.contains(&video_id) {
                    seeds.push(video_id);
                    if seeds.len() >= 3 {
                        break;
                    }
                }
            }
        }
        seeds
    }

    pub fn ask(&self, request: Request) -> AppResult<()> {
        self.lock()
            .as_ref()
            .and_then(|open| open.requests.try_send(request).ok())
            .ok_or(AppError::NotFound)
    }

    /// Sale de la sala. La música sigue sonando aquí.
    pub fn leave(&self) {
        if let Some(task) = self.lock().take().and_then(|open| open.task) {
            task.abort();
        }
        self.player.in_room.store(false, Ordering::Relaxed);
        self.notify();
    }

    /// Lo llama la propia sesión: la sala se cerró o ya no se puede volver.
    pub(super) fn ended(&self, reason: &str) {
        self.lock().take();
        self.player.in_room.store(false, Ordering::Relaxed);
        self.notify();
        self.emit("online://ended", reason);
    }

    pub(super) fn update(&self, change: impl FnOnce(&mut OnlineStatus)) {
        if let Some(open) = self.lock().as_mut() {
            change(&mut open.status);
        }
        self.notify();
    }

    fn notify(&self) {
        self.emit("online://changed", self.status());
    }

    pub(super) fn emit(&self, event: &str, payload: impl Serialize) {
        match serde_json::to_value(payload) {
            Ok(value) => self.sink.emit(event, value),
            Err(error) => tracing::error!(%error, "party online no serializable"),
        }
    }
}

fn is_yt_id(id: &str) -> bool {
    id.len() == 11
        && id
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"-_".contains(&b))
}

/// Admite minúsculas, espacios y guiones, y el texto del QR.
fn clean_code(text: &str) -> Option<String> {
    let text = text.trim().to_uppercase();
    let text = text.strip_prefix("MEISPARTY:").unwrap_or(&text);
    let code: String = text
        .chars()
        .filter(|c| !c.is_whitespace() && *c != '-')
        .collect();
    (code.len() == 8 && code.bytes().all(|b| b.is_ascii_alphanumeric())).then_some(code)
}

#[cfg(test)]
mod tests {
    use super::clean_code;

    #[test]
    fn accepts_the_code_however_it_is_written() {
        for text in ["ABCD2345", " abcd-2345 ", "MEISPARTY:ABCD2345", "abcd 2345"] {
            assert_eq!(clean_code(text).as_deref(), Some("ABCD2345"));
        }
        for text in ["", "ABCD234", "ABCD/345", "../../ab"] {
            assert_eq!(clean_code(text), None);
        }
    }
}
