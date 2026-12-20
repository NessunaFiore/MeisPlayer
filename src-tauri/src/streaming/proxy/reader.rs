//! Cuerpos de respuesta: seguir un archivo que crece o pedir un tramo suelto.

use std::io::SeekFrom;
use std::path::PathBuf;

use axum::body::{Body, Bytes};
use futures_util::stream;
use tokio::io::{AsyncReadExt, AsyncSeekExt};
use tokio::sync::watch;

use super::download::{request, Progress};
use super::range::ByteRange;
use super::Media;
use crate::error::AppResult;
use crate::model::Track;

const BLOCK: u64 = 64 * 1024;

/// Lee hasta donde haya escrito el descargador y espera al resto.
pub async fn follow(
    paths: &[PathBuf; 2],
    range: ByteRange,
    updates: watch::Receiver<Progress>,
) -> AppResult<Body> {
    let [part, complete] = paths;
    // Si la descarga acaba de terminar, el parcial ya se renombró.
    let mut file = match tokio::fs::File::open(part).await {
        Ok(file) => file,
        Err(_) => tokio::fs::File::open(complete).await?,
    };
    file.seek(SeekFrom::Start(range.start)).await?;
    let state = (file, range.start, updates);
    let stream = stream::try_unfold(state, move |(mut file, position, mut updates)| async move {
        if position > range.end {
            return Ok(None);
        }
        let available = loop {
            let progress = updates.borrow_and_update().clone();
            if progress.written > position {
                break progress.written;
            }
            if progress.done || progress.failed.is_some() || updates.changed().await.is_err() {
                return Err(std::io::Error::other("descarga interrumpida"));
            }
        };
        let size = BLOCK
            .min(available - position)
            .min(range.end + 1 - position);
        let mut buffer = vec![0; size as usize];
        file.read_exact(&mut buffer).await?;
        Ok(Some((
            Bytes::from(buffer),
            (file, position + size, updates),
        )))
    });
    Ok(Body::from_stream(stream))
}

/// Salto por delante de la descarga: el tramo va directo, sin guardarse.
pub async fn passthrough(media: &Media, track: &Track, range: ByteRange) -> AppResult<Body> {
    let upstream = media.origin.resolve(track, false).await?;
    let response = match request(&media.http, &upstream, range.start, range.end).await {
        Ok(response) => response,
        Err(_) => {
            let renewed = media.origin.resolve(track, true).await?;
            request(&media.http, &renewed, range.start, range.end).await?
        }
    };
    Ok(Body::from_stream(response.bytes_stream()))
}
