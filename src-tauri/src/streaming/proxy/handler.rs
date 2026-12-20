//! Decide de dónde sale cada petición: archivo local, caché o descarga.

use std::sync::Arc;

use axum::body::Body;
use axum::extract::{Path, State};
use axum::http::{header, HeaderMap, Method, StatusCode};
use axum::response::Response;

use super::download::Progress;
use super::range::{parse, ByteRange};
use super::{file, local, reader, Media};
use crate::model::{Track, TrackRef};

/// Si piden mucho más allá de lo descargado, se pide ese tramo al origen.
const PASSTHROUGH_GAP: u64 = 1024 * 1024;

pub async fn serve_track(
    State(media): State<Arc<Media>>,
    Path((token, key)): Path<(String, String)>,
    method: Method,
    headers: HeaderMap,
) -> Response {
    let host = headers.get(header::HOST).and_then(|v| v.to_str().ok());
    if token != media.token() || host != Some(media.address()) {
        return status(StatusCode::FORBIDDEN);
    }
    let Some(track) = media.track(&key) else {
        return status(StatusCode::NOT_FOUND);
    };
    let wanted = headers
        .get(header::RANGE)
        .and_then(|v| v.to_str().ok())
        .map(str::to_owned);
    let head = method == Method::HEAD;
    let result = match &track.source {
        TrackRef::Local { path } => local::serve(&media, &key, path, wanted, head).await,
        TrackRef::Stream { .. } => remote(&media, &key, &track, wanted, head).await,
    };
    result.unwrap_or_else(|error| {
        tracing::warn!(%error, "no se pudo servir el audio");
        media.set_error(&key, error.code());
        status(StatusCode::BAD_GATEWAY)
    })
}

async fn remote(
    media: &Arc<Media>,
    key: &str,
    track: &Track,
    wanted: Option<String>,
    head: bool,
) -> crate::error::AppResult<Response> {
    if let Some(entry) = media.cache.get(key).await? {
        return file::serve(&entry.path, &entry.mime, entry.size, wanted, head).await;
    }
    let download = media.download(key, track);
    let mut updates = download.subscribe();
    let progress: Progress = updates
        .wait_for(|p| p.total.is_some() || p.failed.is_some())
        .await
        .map(|p| p.clone())
        .map_err(|_| crate::error::AppError::Internal("descarga cancelada".to_owned()))?;
    let Some(total) = progress.total else {
        let code = progress.failed.unwrap_or("network");
        media.set_error(key, code);
        return Ok(status(StatusCode::BAD_GATEWAY));
    };
    let Some(range) = parse(wanted.as_deref(), total) else {
        return Ok(unsatisfiable(total));
    };
    let body = if head {
        Body::empty()
    } else if !progress.done && range.start > progress.written + PASSTHROUGH_GAP {
        reader::passthrough(media, track, range).await?
    } else {
        let paths = [media.cache.part_path(key), media.cache.final_path(key)];
        reader::follow(&paths, range, updates).await?
    };
    Ok(respond(
        body,
        &progress.mime,
        range,
        total,
        wanted.is_some(),
    ))
}

pub fn respond(body: Body, mime: &str, range: ByteRange, total: u64, partial: bool) -> Response {
    let mut builder = Response::builder()
        .header(header::CONTENT_TYPE, mime)
        .header(header::ACCEPT_RANGES, "bytes")
        .header(header::CACHE_CONTROL, "no-store")
        .header(header::CONTENT_LENGTH, range.len());
    if partial {
        builder = builder.status(StatusCode::PARTIAL_CONTENT).header(
            header::CONTENT_RANGE,
            format!("bytes {}-{}/{total}", range.start, range.end),
        );
    }
    builder
        .body(body)
        .unwrap_or_else(|_| status(StatusCode::INTERNAL_SERVER_ERROR))
}

pub fn unsatisfiable(total: u64) -> Response {
    let mut response = status(StatusCode::RANGE_NOT_SATISFIABLE);
    if let Ok(value) = format!("bytes */{total}").parse() {
        response.headers_mut().insert(header::CONTENT_RANGE, value);
    }
    response
}

fn status(code: StatusCode) -> Response {
    let mut response = Response::new(Body::empty());
    *response.status_mut() = code;
    response
}
