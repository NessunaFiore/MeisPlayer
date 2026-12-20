//! Avisos de Windows, con la portada cuando la hay.

use std::path::{Path, PathBuf};

use tauri::{AppHandle, Manager};
use tauri_winrt_notification::{IconCrop, Toast};

use crate::app::AppState;
use crate::model::Track;

/// Solo tiene sentido avisar si no se está viendo la app.
pub fn hidden(app: &AppHandle) -> bool {
    app.webview_windows().values().all(|window| {
        !window.is_visible().unwrap_or(false) || window.is_minimized().unwrap_or(false)
    })
}

pub fn show(app: &AppHandle, title: &str, line: &str, image: Option<&Path>) {
    // Sin instalar no hay identidad propia en el menú Inicio.
    let id = if tauri::is_dev() {
        Toast::POWERSHELL_APP_ID.to_owned()
    } else {
        app.config().identifier.clone()
    };
    let mut toast = Toast::new(&id).title(title).text1(line);
    if let Some(path) = image {
        toast = toast.icon(path, IconCrop::Square, "");
    }
    if let Err(error) = toast.show() {
        tracing::warn!(%error, "no se pudo avisar");
    }
}

/// La portada como archivo: la de la biblioteca ya lo es; la de internet se baja.
async fn cover(app: &AppHandle, track: &Track) -> Option<PathBuf> {
    let state = app.state::<AppState>();
    if let Some(key) = &track.cover_key {
        let file = crate::library::covers::file(&state.covers, key);
        if file.exists() {
            return Some(file);
        }
    }
    let url = track.cover_url.as_deref()?;
    if !url.starts_with("https://") {
        return None;
    }
    let response = state.downloads.tools.http.get(url).send().await.ok()?;
    let bytes = response.error_for_status().ok()?.bytes().await.ok()?;
    let file = std::env::temp_dir().join("meisplayer-notificacion.jpg");
    std::fs::write(&file, bytes).ok()?;
    Some(file)
}

pub fn track(app: AppHandle, track: Track) {
    tauri::async_runtime::spawn(async move {
        let image = cover(&app, &track).await;
        show(
            &app,
            &track.title,
            &track.artists.join(", "),
            image.as_deref(),
        );
    });
}
