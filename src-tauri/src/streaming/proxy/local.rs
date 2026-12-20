//! Archivos del usuario. Lo que el motor no reproduce se convierte a FLAC.

use std::path::Path;
use std::sync::Arc;

use axum::response::Response;

use super::{file, Media};
use crate::error::{AppError, AppResult};

fn native_mime(extension: &str) -> Option<&'static str> {
    Some(match extension {
        "mp3" => "audio/mpeg",
        "flac" => "audio/flac",
        "wav" => "audio/wav",
        "ogg" | "opus" => "audio/ogg",
        "m4a" | "mp4" | "aac" => "audio/mp4",
        "webm" => "audio/webm",
        _ => return None,
    })
}

pub async fn serve(
    media: &Arc<Media>,
    key: &str,
    path: &str,
    wanted: Option<String>,
    head: bool,
) -> AppResult<Response> {
    let source = Path::new(path);
    let extension = source
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or_default()
        .to_ascii_lowercase();
    let size = tokio::fs::metadata(source)
        .await
        .map_err(|_| AppError::NotFound)?
        .len();
    let mut mime = native_mime(&extension);
    // ALAC viaja en el mismo contenedor que AAC pero Chromium no lo decodifica.
    if mime == Some("audio/mp4") && extension != "aac" {
        let codec = crate::ffmpeg::probe(source).await?.codec;
        if codec.as_deref() == Some("alac") {
            mime = None;
        }
    }
    if let Some(mime) = mime {
        return file::serve(source, mime, size, wanted, head).await;
    }
    let _turn = media.converting.lock().await;
    if media.cache.get(key).await?.is_none() {
        let part = media.cache.part_path(key);
        crate::ffmpeg::to_flac(source, &part).await?;
        tokio::fs::rename(&part, media.cache.final_path(key)).await?;
        media
            .cache
            .commit(key, "audio/flac", media.pinned())
            .await?;
    }
    let entry = media.cache.get(key).await?.ok_or(AppError::NotFound)?;
    file::serve(&entry.path, &entry.mime, entry.size, wanted, head).await
}
