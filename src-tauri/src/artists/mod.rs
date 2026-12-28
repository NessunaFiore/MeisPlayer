//! Fotos de artista: se buscan una vez, se guardan y se renuevan de vez en cuando.

mod find;
mod store;

pub use find::artist;

use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use serde_json::json;
use tokio::sync::Notify;

use crate::db::Db;
use crate::error::AppResult;
use crate::events::EventSink;
use crate::innertube::Client;
use crate::library::covers;

/// Para no competir con el arranque de la aplicación.
const START_DELAY: Duration = Duration::from_secs(15);
/// Entre una búsqueda y la siguiente: con cientos de artistas, a propósito despacio.
const PAUSE: Duration = Duration::from_secs(3);
const CHECK_EVERY: Duration = Duration::from_secs(15 * 60);
const SIZE: u32 = 512;

pub struct Photos {
    dir: PathBuf,
    db: Db,
    innertube: Arc<Client>,
    http: reqwest::Client,
    sink: Arc<dyn EventSink>,
    wake: Notify,
}

fn now() -> i64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |t| i64::try_from(t.as_secs()).unwrap_or(0))
}

impl Photos {
    pub fn new(
        dir: PathBuf,
        db: Db,
        innertube: Arc<Client>,
        http: reqwest::Client,
        sink: Arc<dyn EventSink>,
    ) -> Arc<Self> {
        Arc::new(Self {
            dir,
            db,
            innertube,
            http,
            sink,
            wake: Notify::new(),
        })
    }

    pub fn dir(&self) -> &Path {
        &self.dir
    }

    /// Pide una pasada nueva (la biblioteca cambió).
    pub fn kick(&self) {
        self.wake.notify_one();
    }

    /// Nombre del artista -> dirección de su foto.
    pub async fn urls(&self) -> AppResult<HashMap<String, String>> {
        let files = self.db.call(store::files).await?;
        Ok(files
            .into_iter()
            .filter(|(_, file)| self.dir.join(file).exists())
            .map(|(name, file)| (name, format!("http://cover.localhost/artist/{file}")))
            .collect())
    }

    pub fn start(self: &Arc<Self>) {
        let this = self.clone();
        tauri::async_runtime::spawn(async move {
            tokio::time::sleep(START_DELAY).await;
            loop {
                if let Err(error) = this.pass().await {
                    // Sin red o con YouTube limitando: se deja para más tarde.
                    tracing::debug!(code = error.code(), "pasada de fotos de artista detenida");
                }
                tokio::select! {
                    () = this.wake.notified() => {}
                    () = tokio::time::sleep(CHECK_EVERY) => {}
                }
            }
        });
    }

    /// Un artista cada vez; cualquier fallo de red corta la pasada sin marcar nada.
    async fn pass(&self) -> AppResult<()> {
        tokio::fs::create_dir_all(&self.dir).await?;
        loop {
            let at = now();
            let pending = self.db.call(move |c| store::pending(c, at)).await?;
            if pending.is_empty() {
                return Ok(());
            }
            for name in pending {
                let file = self.fetch(&name).await?;
                let (saved, stamp) = (name.clone(), now());
                let replaced = self
                    .db
                    .call(move |c| store::save(c, &saved, file.as_deref(), stamp))
                    .await?;
                if let Some(old) = replaced {
                    let _ = tokio::fs::remove_file(self.dir.join(old)).await;
                }
                self.sink.emit("artists://changed", json!({ "name": name }));
                tokio::time::sleep(PAUSE).await;
            }
        }
    }

    /// `Ok(None)`: no hay foto fiable. `Err`: no se pudo preguntar.
    async fn fetch(&self, name: &str) -> AppResult<Option<String>> {
        let Some(url) = find::photo_url(&self.innertube, name).await? else {
            return Ok(None);
        };
        let response = self.http.get(&url).send().await?;
        // Una imagen retirada no debe detener la búsqueda de las demás.
        if matches!(response.status().as_u16(), 400 | 403 | 404 | 410) {
            return Ok(None);
        }
        let response = response.error_for_status()?;
        let bytes = response.bytes().await?;
        let file = format!("{:016x}.jpg", fastrand::u64(..));
        let (raw, target) = (self.dir.join(format!("{file}.src")), self.dir.join(&file));
        tokio::fs::write(&raw, &bytes).await?;
        let made = covers::square(&raw, &target, SIZE).await;
        let _ = tokio::fs::remove_file(&raw).await;
        Ok(made?.then_some(file))
    }
}
