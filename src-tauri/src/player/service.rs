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
use crate::model::{PlayerStatus, QueueItem, Settings};
use crate::streaming::proxy::Media;
use crate::streaming::Similar;

const SAVE_EVERY: Duration = Duration::from_secs(5);
/// Esperas antes de cada intento de buscar parecidas. La primera deja cargar la canción.
const EXTEND_AFTER: [Duration; 3] = [
    Duration::from_secs(2),
    Duration::from_secs(10),
    Duration::from_secs(30),
];

pub struct PlayerService {
    controller: Mutex<Controller>,
    media: Arc<Media>,
    similar: Similar,
    sink: Arc<dyn EventSink>,
    db: Db,
    saved_at: Mutex<Instant>,
    pub history_enabled: AtomicBool,
    pub auto_queue: AtomicBool,
    /// Última carga anotada en el historial.
    recorded: AtomicU32,
}

impl PlayerService {
    pub fn new(
        controller: Controller,
        media: Arc<Media>,
        similar: Similar,
        sink: Arc<dyn EventSink>,
        db: Db,
        settings: &Settings,
    ) -> Self {
        Self {
            controller: Mutex::new(controller),
            media,
            similar,
            sink,
            db,
            saved_at: Mutex::new(Instant::now()),
            history_enabled: AtomicBool::new(settings.history_enabled),
            auto_queue: AtomicBool::new(settings.extends_queue()),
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

    /// Cuenta como escuchada a los 30 s o a la mitad, una vez por carga.
    fn remember(&self, controller: &Controller) {
        let state = controller.state();
        let half = state.duration_ms.map_or(u32::MAX, |d| d / 2);
        if state.status != PlayerStatus::Playing
            || state.position_ms < half.min(30_000)
            || !self.history_enabled.load(Ordering::Relaxed)
            || self.recorded.swap(controller.generation, Ordering::Relaxed) == controller.generation
        {
            return;
        }
        let Some(item) = state.item else {
            return;
        };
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
                let service = self.clone();
                tokio::spawn(async move { service.extend(*item).await });
            }
        }
    }

    /// Busca canciones parecidas a la última y las añade detrás.
    async fn extend(self: Arc<Self>, item: QueueItem) {
        for wait in EXTEND_AFTER {
            tokio::time::sleep(wait).await;
            let wanted = self.auto_queue.load(Ordering::Relaxed)
                && self.read(|c| c.playlist.queue().current_id() == Some(item.item_id.as_str()));
            if !wanted {
                return;
            }
            match self.similar.to(&item.track).await {
                Ok(found) => return self.apply(|c| c.extend(&item.item_id, found)),
                Err(error) => tracing::warn!(%error, "no se pudieron buscar parecidas"),
            }
        }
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
            controller.failed(generation, code)
        });
    }
}
