//! Lo que ocurre fuera de la ventana: bandeja, barra de tareas, avisos y Discord.

pub mod autostart;
mod discord;
mod notify;
mod texts;
mod thumbbar;
mod thumbicons;
mod tray;

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc::Sender;
use std::sync::{Mutex, MutexGuard, PoisonError};

use serde_json::Value;
use tauri::{AppHandle, Listener, Manager};

use crate::app::AppState;
use crate::downloader::batch;
use crate::model::{Batch, Job, JobStatus, PlayerState, PlayerStatus, Settings};

struct Seen {
    settings: Settings,
    track: Option<String>,
    /// Durante una descarga, las que ya habían terminado antes de empezarla.
    downloading: Option<Vec<u32>>,
}

pub struct Integrations {
    seen: Mutex<Seen>,
    discord: Sender<discord::Message>,
    close_to_tray: AtomicBool,
}

impl Integrations {
    fn seen(&self) -> MutexGuard<'_, Seen> {
        self.seen.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn closes_to_tray(&self) -> bool {
        self.close_to_tray.load(Ordering::Relaxed)
    }

    fn state(&self, app: &AppHandle, state: PlayerState) {
        let playing = state.status == PlayerStatus::Playing;
        thumbbar::set_playing(app, playing);
        if let Some(item) = state.item.as_ref().filter(|_| playing) {
            let track = &item.track;
            let (new, announce) = {
                let mut seen = self.seen();
                let new = seen.track.as_deref() != Some(track.id.as_str());
                seen.track = Some(track.id.clone());
                (new, seen.settings.notifications)
            };
            if new {
                tray::tooltip(
                    app,
                    &format!("{} - {}", track.title, track.artists.join(", ")),
                );
                if announce && notify::hidden(app) {
                    notify::track(app.clone(), track.clone());
                }
            }
        }
        let _ = self.discord.send(discord::Message::State(Box::new(state)));
    }

    fn downloads(&self, app: &AppHandle) {
        let batch: Batch = app.state::<AppState>().downloads.snapshot();
        let (old, finished, announce, t) = {
            let mut seen = self.seen();
            let finished = !batch.running && seen.downloading.is_some();
            let old = seen.downloading.take().unwrap_or_else(|| ended(&batch));
            seen.downloading = batch.running.then(|| old.clone());
            (
                old,
                finished,
                seen.settings.notifications,
                texts::of(seen.settings.language),
            )
        };
        // Lo que terminó en esta descarga, no lo que ya estaba en la lista.
        let done = ended(&batch).iter().filter(|id| !old.contains(id)).count();
        if batch.running {
            let total = done + batch::waiting(&batch).count();
            tray::tooltip(app, &format!("{} {done}/{total}", t.downloading));
        } else if finished {
            tray::tooltip(app, crate::channel::NAME);
            if announce {
                let failed = |j: &&Job| j.status == JobStatus::Failed && !old.contains(&j.id);
                let good = done - batch.jobs.iter().filter(failed).count();
                notify::show(app, t.downloads_done, &format!("{good}/{done}"), None);
            }
        }
    }
}

fn ended(batch: &Batch) -> Vec<u32> {
    let over = |j: &&Job| {
        matches!(
            j.status,
            JobStatus::Done | JobStatus::Skipped | JobStatus::Failed
        )
    };
    batch.jobs.iter().filter(over).map(|j| j.id).collect()
}

/// Se llama una vez, desde el hilo de la interfaz y con la ventana ya creada.
pub fn start(app: &AppHandle, settings: Settings) -> tauri::Result<()> {
    tray::create(app, texts::of(settings.language))?;
    thumbbar::install(app);
    app.manage(Integrations {
        discord: discord::start(app.clone(), settings.clone()),
        close_to_tray: AtomicBool::new(settings.close_to_tray),
        seen: Mutex::new(Seen {
            settings,
            track: None,
            downloading: None,
        }),
    });
    listen(app);
    Ok(())
}

fn listen(app: &AppHandle) {
    let handle = app.clone();
    app.listen_any("player://state", move |event| {
        if let Ok(state) = serde_json::from_str::<PlayerState>(event.payload()) {
            // Fuera del hilo que emite, que tiene tomado el reproductor.
            let handle = handle.clone();
            tauri::async_runtime::spawn(async move {
                handle.state::<Integrations>().state(&handle, state);
            });
        }
    });
    let handle = app.clone();
    app.listen_any("player://position", move |event| {
        let payload: Value = serde_json::from_str(event.payload()).unwrap_or_default();
        if let Some(ms) = payload["positionMs"].as_u64() {
            let message = discord::Message::Position(u32::try_from(ms).unwrap_or(u32::MAX));
            let _ = handle.state::<Integrations>().discord.send(message);
        }
    });
    for name in ["download://batch", "download://job"] {
        let handle = app.clone();
        app.listen_any(name, move |_| {
            let handle = handle.clone();
            tauri::async_runtime::spawn(async move {
                handle.state::<Integrations>().downloads(&handle);
            });
        });
    }
}

/// La app sigue en marcha junto al reloj: se avisa, como hacía la versión 5.
pub fn hidden_notice(app: &AppHandle) {
    let Some(integrations) = app.try_state::<Integrations>() else {
        return;
    };
    let t = texts::of(integrations.seen().settings.language);
    notify::show(app, t.minimized, t.still_running, None);
}

pub fn settings_changed(app: &AppHandle, settings: &Settings) {
    let Some(integrations) = app.try_state::<Integrations>() else {
        return;
    };
    integrations
        .close_to_tray
        .store(settings.close_to_tray, Ordering::Relaxed);
    integrations.seen().settings = settings.clone();
    tray::relabel(app, texts::of(settings.language));
    let _ = integrations
        .discord
        .send(discord::Message::Settings(Box::new(settings.clone())));
}
