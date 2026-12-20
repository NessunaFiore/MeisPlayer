//! Sirve un archivo completo del disco respetando Range.

use std::io::SeekFrom;
use std::path::Path;

use axum::body::Body;
use axum::response::Response;
use tokio::io::{AsyncReadExt, AsyncSeekExt};
use tokio_util::io::ReaderStream;

use super::handler::{respond, unsatisfiable};
use super::range::parse;
use crate::error::AppResult;

pub async fn serve(
    path: &Path,
    mime: &str,
    size: u64,
    wanted: Option<String>,
    head: bool,
) -> AppResult<Response> {
    let Some(range) = parse(wanted.as_deref(), size) else {
        return Ok(unsatisfiable(size));
    };
    let body = if head {
        Body::empty()
    } else {
        let mut file = tokio::fs::File::open(path).await?;
        file.seek(SeekFrom::Start(range.start)).await?;
        Body::from_stream(ReaderStream::new(file.take(range.len())))
    };
    Ok(respond(body, mime, range, size, wanted.is_some()))
}
