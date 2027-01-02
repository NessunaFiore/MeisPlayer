//! Ejecuta los efectos del controlador: eventos, proxy, precarga y guardado.

use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::{Arc, Mutex, PoisonError};
use std::time::{Duration, Instant};

use serde::Serialize;
use serde_json::json;

use super::controller::{Controller, Effect};
use super::persistence::{save, Saved};
use crate::db::Db;
use crate::events::EventSink;
use crate::innertube::Client;
use crate::model::{PlayerStatus, QueueItem, Settings, TrackRef};
use crate::streaming::proxy::Media;
use crate::streaming::Similar;

const SAVE_EVERY: Duration = Duration::from_secs(5);
/// Esperas antes de cada intento de buscar parecidas. La primera deja cargar la canción.
const EXTEND_AFTER: [Duration; 3] = [
    Duration::from_secs(2),
    Duration::from_secs(10),
    Duration::from_secs(30),
];

fn heard_after(duration_ms: Option<u32>) -> u32 {
    duration_ms.map_or(30_000, |d| (d / 2).min(30_000))
}

pub struct PlayerService {
    controller: Mutex<Controller>,
    media: Arc<Media>,
    similar: Similar,
    account: Arc<Client>,
    sink: Arc<dyn EventSink>,
    db: Db,
    saved_at: Mutex<Instant>,
    pub history_enabled: AtomicBool,
    pub youtube_history: AtomicBool,
    pub auto_queue: AtomicBool,
    /// En una party online la cola la llevan entre todos: no se añaden parecidas.
    pub in_room: AtomicBool,
    /// Última carga anotada en el historial.
    recorded: AtomicU32,
}

impl PlayerService {
    pub fn new(
        controller: Controller,
        media: Arc<Media>,
        account: Arc<Client>,
        sink: Arc<dyn EventSink>,
        db: Db,
        settings: &Settings,
    ) -> Self {
        Self {
            controller: Mutex::new(controller),
            media,
            similar: Similar::new(account.clone()),
            account,
            sink,
            db,
            saved_at: Mutex::new(Instant::now()),
            history_enabled: AtomicBool::new(settings.history_enabled),
            youtube_history: AtomicBool::new(settings.youtube_history),
            auto_queue: AtomicBool::new(settings.extends_queue()),
            in_room: AtomicBool::new(false),
            recorded: AtomicU32::new(0),
        }
    }

    fn lock(&self) -> std::sync::MutexGuard<'_, Controller> {
        self.controller
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
    }

    pub fn read<T>(&self, query: impl FnOnce(&Controller) -> T) -> T {
        query(&self.lock())
    }

    /// Los efectos se ejecutan con el candado tomado para no desordenar eventos.
    pub fn apply(self: &Arc<Self>, action: impl FnOnce(&mut Controller) -> Vec<Effect>) {
        let mut controller = self.lock();
        let effects = action(&mut controller);
        let mut important = false;
        let mut moved = false;
        for effect in effects {
            important |= matches!(effect, Effect::State | Effect::Queue);
            moved |= effect == Effect::Position;
            self.run(&controller, effect);
        }
        self.remember(&controller);
        let due = {
            let mut saved_at = self.saved_at.lock().unwrap_or_else(PoisonError::into_inner);
            let due = important || (moved && saved_at.elapsed() >= SAVE_EVERY);
            if due {
                *saved_at = Instant::now();
            }
            due
        };
        if due {
            let snapshot = Saved::capture(&controller);
            let db = self.db.clone();
            tokio::spawn(async move {
                if let Err(error) = db.call(move |c| save(c, &snapshot)).await {
                    tracing::warn!(%error, "no se pudo guardar la cola");
                }
            });
        }
    }

    /// The user moves on. Leaving before it counts as heard is noted for recommendations.
    pub fn skip(self: &Arc<Self>) {
        let state = self.read(Controller::state);
        let early = state.status == PlayerStatus::Playing
            && state.position_ms < heard_after(state.duration_ms);
        if let Some(item) = state.item.filter(|_| early) {
            if self.history_enabled.load(Ordering::Relaxed) {
                let db = self.db.clone();
                tokio::spawn(async move {
                    let saved = db.call(move |c| crate::history::skip(c, &item.track)).await;
                    if let Err(error) = saved {
                        tracing::warn!(code = error.code(), "skip not saved");
                    }
                });
            }
        }
        self.apply(Controller::next);
    }

    /// Cuenta como escuchada a los 30 s o a la mitad, una vez por carga.
    fn remember(&self, controller: &Controller) {
        let state = controller.state();
        if state.status != PlayerStatus::Playing
            || state.position_ms < heard_after(state.duration_ms)
            || self.recorded.swap(controller.generation, Ordering::Relaxed) == controller.generation
        {
            return;
        }
        let Some(item) = state.item else {
            return;
        };
        if let TrackRef::Stream { video_id } = &item.track.source {
            if self.youtube_history.load(Ordering::Relaxed) {
                let (account, video) = (self.account.clone(), video_id.clone());
                tokio::spawn(async move {
                    match account.mark_listened(&video).await {
                        Ok(()) => tracing::info!("escucha anotada en YouTube Music"),
                        Err(error) => tracing::warn!(%error, "no se anotó en YouTube Music"),
                    }
                });
            }
        }
        if !self.history_enabled.load(Ordering::Relaxed) {
            return;
        }
        let db = self.db.clone();
        tokio::spawn(async move {
            let saved = db
                .call(move |c| crate::history::record(c, &item.track))
                .await;
            if let Err(error) = saved {
                tracing::warn!(%error, "no se pudo anotar en el historial");
            }
        });
    }

    /// Guardado síncrono al cerrar.
    pub async fn flush(&self) {
        let snapshot = Saved::capture(&self.lock());
        if let Err(error) = self.db.call(move |c| save(c, &snapshot)).await {
            tracing::warn!(%error, "no se pudo guardar la cola");
        }
    }

    fn send(&self, event: &str, payload: impl Serialize) {
        match serde_json::to_value(payload) {
            Ok(value) => self.sink.emit(event, value),
            Err(error) => tracing::error!(%error, "evento no serializable"),
        }
    }

    fn control(&self, action: &str, value: Option<f64>) {
        self.send(
            "audio://control",
            json!({ "action": action, "value": value }),
        );
    }

    fn run(self: &Arc<Self>, controller: &Controller, effect: Effect) {
        match effect {
            Effect::Load { start_ms, autoplay } => {
                if let Some(item) = controller.playlist.queue().current() {
                    let url = self.media.register(&item.track);
                    self.send(
                        "audio://load",
                        json!({ "generation": controller.generation, "url": url,
                                "startMs": start_ms, "autoplay": autoplay }),
                    );
                }
            }
            Effect::Play => self.control("play", None),
            Effect::Pause => self.control("pause", None),
            Effect::Stop => self.control("stop", None),
            Effect::Seek(ms) => self.control("seek", Some(f64::from(ms))),
            Effect::Volume => {
                let level = if controller.muted {
                    0.0
                } else {
                    controller.volume
                };
                self.control("volume", Some(f64::from(level)));
            }
            Effect::State => self.send("player://state", controller.state()),
            Effect::Position => {
                let (position, duration) = controller.position();
                self.send(
                    "player://position",
                    json!({ "positionMs": position, "durationMs": duration }),
                );
            }
            Effect::Queue => self.send("queue://changed", controller.snapshot()),
            Effect::Preload(item) => {
                let url = self.media.register(&item.track);
                self.send("audio://preload", json!({ "url": url }));
                let media = self.media.clone();
                tokio::spawn(async move {
                    if let Err(error) = media.prefetch(&item.track).await {
                        tracing::warn!(%error, "no se pudo adelantar la siguiente");
                    }
                });
            }
            Effect::Extend(item) => {
                let (service, generation) = (self.clone(), controller.generation);
                tokio::spawn(async move { service.extend(*item, generation).await });
            }
        }
    }

    /// Busca canciones parecidas a la última y las propone detrás.
    async fn extend(self: Arc<Self>, item: QueueItem, generation: u32) {
        for wait in EXTEND_AFTER {
            tokio::time::sleep(wait).await;
            let wanted = self.auto_queue.load(Ordering::Relaxed)
                && !self.in_room.load(Ordering::Relaxed)
                && self.read(|c| c.generation == generation && c.wants_suggestions());
            if !wanted {
                return;
            }
            match self.similar.to(&item.track).await {
                Ok(_) if self.in_room.load(Ordering::Relaxed) => return,
                Ok(found) => return self.apply(|c| c.suggest(&item.item_id, found)),
                Err(error) => tracing::warn!(%error, "no se pudieron buscar parecidas"),
            }
        }
    }

    /// Canciones parecidas a `track` usando el mismo motor de recomendaciones local.
    pub async fn similar_to(
        &self,
        track: &crate::model::Track,
    ) -> crate::error::AppResult<Vec<crate::model::Track>> {
        self.similar.to(track).await
    }

    /// Motivo por el que el motor de audio no pudo reproducir la pista actual.
    pub fn fail(self: &Arc<Self>, generation: u32) {
        self.apply(|controller| {
            let code = controller
                .playlist
                .queue()
                .current()
                .and_then(|item| self.media.error_for(&item.track))
                .unwrap_or("source_unavailable");
            controller.failed(generation, code, self.in_room.load(Ordering::Relaxed))
        });
    }
}

#[cfg(test)]
mod tests {
    use super::heard_after;

    #[test]
    fn heard_at_thirty_seconds_or_half_of_a_short_song() {
        assert_eq!(heard_after(None), 30_000);
        assert_eq!(heard_after(Some(200_000)), 30_000);
        assert_eq!(heard_after(Some(40_000)), 20_000);
    }
}
