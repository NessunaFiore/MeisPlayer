//! Descarga por bloques a `.part`, con renovación de URL y reintentos.

use std::sync::Arc;
use std::time::Duration;

use tokio::io::AsyncWriteExt;
use tokio::sync::watch;

use super::Media;
use crate::error::{AppError, AppResult};
use crate::model::Track;
use crate::streaming::Upstream;

const RETRIES: u32 = 3;

#[derive(Debug, Clone, Default)]
pub struct Progress {
    pub total: Option<u64>,
    pub mime: String,
    pub written: u64,
    pub done: bool,
    pub failed: Option<&'static str>,
}

pub struct Download {
    progress: watch::Sender<Progress>,
}

impl Download {
    pub fn new() -> Self {
        Self {
            progress: watch::Sender::new(Progress::default()),
        }
    }

    pub fn subscribe(&self) -> watch::Receiver<Progress> {
        self.progress.subscribe()
    }
}

pub fn spawn(media: Arc<Media>, key: String, track: Track, download: Arc<Download>) {
    tokio::spawn(async move {
        if let Err(error) = run(&media, &key, &track, &download).await {
            tracing::warn!(%error, "descarga de audio fallida");
            media.set_error(&key, error.code());
            download
                .progress
                .send_modify(|p| p.failed = Some(error.code()));
            if let Err(error) = tokio::fs::remove_file(media.cache.part_path(&key)).await {
                tracing::debug!(%error, "no había parcial que borrar");
            }
        }
        media.finished(&key);
    });
}

async fn run(media: &Arc<Media>, key: &str, track: &Track, download: &Download) -> AppResult<()> {
    let part = media.cache.part_path(key);
    let mut file = tokio::fs::File::create(&part).await?;
    let mut upstream = media.origin.resolve(track, false).await?;
    let mime = upstream.mime.clone();
    let mut offset = 0u64;
    let mut total: Option<u64> = None;
    let mut failures = 0u32;

    while total.is_none_or(|t| offset < t) {
        let before = offset;
        let outcome = async {
            let response =
                request(&media.http, &upstream, offset, offset + media.chunk - 1).await?;
            let size = full_size(&response, offset)?;
            if total.is_some_and(|known| known != size) {
                return Err(AppError::Network("el origen cambió de tamaño".to_owned()));
            }
            total = Some(size);
            download.progress.send_modify(|p| {
                p.total = Some(size);
                p.mime = mime.clone();
            });
            let mut response = response;
            while let Some(bytes) = response.chunk().await? {
                file.write_all(&bytes).await?;
                file.flush().await?;
                offset += bytes.len() as u64;
                download.progress.send_modify(|p| p.written = offset);
            }
            Ok(())
        }
        .await;

        match outcome {
            Ok(()) if offset > before => failures = 0,
            result => {
                failures += 1;
                if failures > RETRIES {
                    return result.and(Err(AppError::Network("respuesta vacía".to_owned())));
                }
                tokio::time::sleep(Duration::from_millis(200 * u64::from(failures))).await;
                // URL caducada o rechazada: se renueva y se sigue en el mismo byte.
                upstream = media.origin.resolve(track, true).await?;
            }
        }
    }

    drop(file);
    tokio::fs::rename(&part, media.cache.final_path(key)).await?;
    media.cache.commit(key, &mime, media.pinned()).await?;
    download.progress.send_modify(|p| p.done = true);
    Ok(())
}

pub async fn request(
    http: &reqwest::Client,
    upstream: &Upstream,
    start: u64,
    end: u64,
) -> AppResult<reqwest::Response> {
    let mut builder = http.get(&upstream.url);
    for (name, value) in &upstream.headers {
        builder = builder.header(name, value);
    }
    let response = builder
        .header(reqwest::header::RANGE, format!("bytes={start}-{end}"))
        .send()
        .await?;
    if !response.status().is_success() {
        return Err(AppError::Network(format!(
            "el origen respondió {}",
            response.status()
        )));
    }
    Ok(response)
}

/// Tamaño total según `Content-Range`, o `Content-Length` si ignoran el tramo.
fn full_size(response: &reqwest::Response, offset: u64) -> AppResult<u64> {
    let from_range = response
        .headers()
        .get(reqwest::header::CONTENT_RANGE)
        .and_then(|v| v.to_str().ok())
        .and_then(|v| v.rsplit('/').next()?.parse().ok());
    let whole = (offset == 0 && response.status().as_u16() == 200)
        .then(|| response.content_length())
        .flatten();
    from_range
        .or(whole)
        .ok_or_else(|| AppError::Network("el origen no indicó el tamaño".to_owned()))
}
