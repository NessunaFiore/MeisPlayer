//! Descarga la lista de una en una, con pausa y parada tras la canción en curso.

mod shelf;

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use serde_json::json;
use tokio::sync::Notify;

use super::history::{self, New};
use super::{batch, round, SavedFiles, Tools};
use crate::db::Db;
use crate::error::{AppError, AppResult};
use crate::events::EventSink;
use crate::library::scanner::Scanner;
use crate::model::{AudioFormat, Batch, DownloadOptions, Job, JobStatus, Song};

pub struct Downloads {
    pub tools: Tools,
    saved: Arc<SavedFiles>,
    scanner: Arc<Scanner>,
    db: Db,
    sink: Arc<dyn EventSink>,
    batch: Mutex<Batch>,
    stop: AtomicBool,
    resume: Notify,
}

impl Downloads {
    pub fn new(
        tools: Tools,
        saved: Arc<SavedFiles>,
        scanner: Arc<Scanner>,
        db: Db,
        sink: Arc<dyn EventSink>,
        batch: Batch,
    ) -> Self {
        Self {
            tools,
            saved,
            scanner,
            db,
            sink,
            batch: Mutex::new(batch),
            stop: AtomicBool::new(false),
            resume: Notify::new(),
        }
    }

    fn lock(&self) -> MutexGuard<'_, Batch> {
        self.batch.lock().unwrap_or_else(PoisonError::into_inner)
    }

    /// Ya está descargada y su archivo sigue en el disco.
    pub fn has(&self, video_id: &str) -> bool {
        self.saved.get(video_id).is_some()
    }

    pub fn snapshot(&self) -> Batch {
        self.lock().clone()
    }

    /// Cambia la lista, la guarda y avisa a la interfaz.
    pub async fn change(&self, edit: impl FnOnce(&mut Batch) -> AppResult<()>) -> AppResult<Batch> {
        let snapshot = {
            let mut batch = self.lock();
            edit(&mut batch)?;
            batch.clone()
        };
        let copy = snapshot.clone();
        self.db.call(move |c| batch::save(c, &copy)).await?;
        self.sink.emit("download://batch", json!(snapshot));
        Ok(snapshot)
    }

    fn update(&self, id: u32, edit: impl FnOnce(&mut Job)) {
        let job = {
            let mut batch = self.lock();
            batch.jobs.iter_mut().find(|j| j.id == id).map(|job| {
                edit(job);
                job.clone()
            })
        };
        if let Some(job) = job {
            self.sink.emit("download://job", json!(job));
        }
    }

    pub async fn pause(&self) -> AppResult<Batch> {
        self.change(|b| {
            b.paused = b.running;
            Ok(())
        })
        .await
    }

    pub async fn unpause(&self) -> AppResult<Batch> {
        let batch = self
            .change(|b| {
                b.paused = false;
                Ok(())
            })
            .await?;
        self.resume.notify_one();
        Ok(batch)
    }

    /// Termina la canción en curso y no sigue.
    pub async fn stop(&self) -> AppResult<Batch> {
        self.stop.store(true, Ordering::Release);
        self.unpause().await
    }

    /// Descarga todo lo marcado de la lista.
    pub async fn start(self: &Arc<Self>, options: DownloadOptions) -> AppResult<Batch> {
        self.begin(options, None).await
    }

    /// Descarga solo estas, sin tocar el resto de la lista.
    pub async fn direct(
        self: &Arc<Self>,
        songs: Vec<Song>,
        options: DownloadOptions,
    ) -> AppResult<Batch> {
        self.begin(options, Some(songs)).await
    }

    async fn begin(
        self: &Arc<Self>,
        options: DownloadOptions,
        songs: Option<Vec<Song>>,
    ) -> AppResult<Batch> {
        if options.folder.trim().is_empty() {
            return Err(AppError::InvalidInput("falta la carpeta"));
        }
        let mut already = false;
        let asked = self
            .change(|b| {
                already = b.running;
                // Pedir algo anula una parada que aún no terminó.
                let stopping = self.stop.swap(false, Ordering::AcqRel);
                round::open(b, options, songs, stopping);
                Ok(())
            })
            .await;
        if asked.is_err() && !already {
            // Nadie va a descargar: no puede quedar como si estuviera en marcha.
            round::close(&mut self.lock());
        }
        let snapshot = asked?;
        if !already {
            let this = self.clone();
            tauri::async_runtime::spawn(async move { this.run().await });
        }
        Ok(snapshot)
    }

    async fn run(self: Arc<Self>) {
        while self.round().await {}
    }

    /// Verdadero si, al cerrar, había llegado otra canción.
    async fn round(&self) -> bool {
        let mut broken = false;
        while !self.stop.load(Ordering::Acquire) {
            if self.lock().paused {
                self.resume.notified().await;
                continue;
            }
            let next = batch::next(&self.lock());
            let Some(id) = next else {
                break;
            };
            if let Err(error) = self.one(id).await {
                tracing::warn!(code = error.code(), "no se pudo guardar el avance");
                round::give_up(&mut self.lock(), id, error.code());
                broken = true;
                break;
            }
        }
        let mut more = false;
        let ended = self
            .change(|b| {
                more = round::goes_on(b, broken || self.stop.load(Ordering::Acquire));
                Ok(())
            })
            .await;
        if let Err(error) = ended {
            tracing::warn!(code = error.code(), "no se pudo cerrar la descarga");
            // Sin guardar, pero la pantalla sí debe enterarse.
            self.sink.emit("download://batch", json!(self.snapshot()));
        }
        more
    }

    async fn record(
        &self,
        song: &Song,
        format: AudioFormat,
        status: JobStatus,
        path: &str,
        reason: &'static str,
    ) -> AppResult<()> {
        let (song, path) = (song.clone(), path.to_owned());
        self.db
            .call(move |c| {
                let entry = New {
                    song: &song,
                    format,
                    path: &path,
                    failed: status == JobStatus::Failed,
                    reason,
                    date: "",
                };
                history::add(c, &entry)
            })
            .await
    }

    async fn one(&self, id: u32) -> AppResult<()> {
        let found = {
            let batch = self.lock();
            let job = batch.jobs.iter().find(|j| j.id == id);
            job.map(|j| (j.song.clone(), j.list.clone(), batch.options.clone()))
        };
        let Some((mut song, list, options)) = found else {
            return Ok(());
        };
        self.update(id, |j| j.status = JobStatus::Downloading);
        let work = self.tools.scratch.join(id.to_string());
        let _ = std::fs::remove_dir_all(&work);
        std::fs::create_dir_all(&work)?;
        let mut shown = 0;
        let result = self
            .tools
            .download(
                &mut song,
                &options,
                &work,
                |percent| {
                    // Un aviso cada pocos puntos basta para la barra.
                    if percent >= shown + 4 || (percent == 100 && shown < 100) {
                        shown = percent;
                        self.update(id, |j| j.percent = percent);
                    }
                },
                || self.update(id, |j| j.status = JobStatus::Converting),
            )
            .await;
        let _ = std::fs::remove_dir_all(&work);
        let (status, path, reason) = match result {
            Ok(done) => (done.status, done.path.to_string_lossy().into_owned(), ""),
            Err(error) => {
                tracing::warn!(code = error.code(), "descarga fallida");
                (JobStatus::Failed, String::new(), error.code())
            }
        };
        if status != JobStatus::Skipped {
            self.record(&song, options.format, status, &path, reason)
                .await?;
        }
        if status != JobStatus::Failed {
            self.include(options.folder, &path);
            self.keep(&song, list, &path).await?;
        }
        self.update(id, |j| {
            j.song = song;
            j.status = status;
            if status != JobStatus::Failed {
                batch::complete(j);
            }
            j.percent = 100;
            j.reason = (!reason.is_empty()).then(|| reason.to_owned());
            j.path = (!path.is_empty()).then_some(path);
        });
        self.change(|_| Ok(())).await.map(drop)
    }
}
