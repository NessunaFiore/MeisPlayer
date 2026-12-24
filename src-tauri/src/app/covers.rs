//! Protocolo `cover`: sirve miniaturas guardadas con una dirección estable.

use std::path::{Path, PathBuf};

use tauri::http::{header, Request, Response, StatusCode};

use super::AppState;

/// `/<clave>` es una portada de álbum; `/list/<archivo>`, la de una lista y `/artist/<archivo>`, la de un artista.
fn locate(state: &AppState, path: &str) -> Option<PathBuf> {
    let (dir, name) = if let Some(file) = path.strip_prefix("list/") {
        (state.playlist_covers.as_path(), file.to_owned())
    } else if let Some(file) = path.strip_prefix("artist/") {
        (state.artists.dir(), file.to_owned())
    } else {
        (state.covers.as_path(), format!("{path}.jpg"))
    };
    // Solo un nombre de archivo: nada de rutas.
    let plain = Path::new(&name)
        .file_name()
        .is_some_and(|f| f == name.as_str());
    plain.then(|| dir.join(name))
}

pub fn serve(state: &AppState, request: &Request<Vec<u8>>) -> Response<Vec<u8>> {
    let path = request.uri().path().trim_start_matches('/');
    let found = locate(state, path).and_then(|file| std::fs::read(file).ok());
    let status = if found.is_some() {
        StatusCode::OK
    } else {
        StatusCode::NOT_FOUND
    };
    let mut response = Response::new(found.unwrap_or_default());
    *response.status_mut() = status;
    let mime = header::HeaderValue::from_static("image/jpeg");
    response.headers_mut().insert(header::CONTENT_TYPE, mime);
    // La interfaz lee los píxeles para teñir la hoja del vinilo.
    let any = header::HeaderValue::from_static("*");
    response
        .headers_mut()
        .insert(header::ACCESS_CONTROL_ALLOW_ORIGIN, any);
    response
}
