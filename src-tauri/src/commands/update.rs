//! Actualización firmada desde la última publicación de GitHub.

use std::sync::atomic::{AtomicU64, Ordering};

use serde::Serialize;
use serde_json::json;
use tauri::{AppHandle, Emitter, State};
use tauri_plugin_updater::{Update, UpdaterExt};
use ts_rs::TS;

use crate::app::AppState;
use crate::error::{AppError, AppResult};

#[derive(Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct UpdateInfo {
    pub version: String,
}

fn failed(error: tauri_plugin_updater::Error) -> AppError {
    tracing::warn!(%error, "actualización");
    AppError::Internal("no se pudo actualizar".to_owned())
}

async fn newer(app: &AppHandle) -> AppResult<Option<Update>> {
    app.updater().map_err(failed)?.check().await.map_err(failed)
}

/// `None` si ya se tiene la última.
#[tauri::command]
pub async fn update_check(app: AppHandle) -> AppResult<Option<UpdateInfo>> {
    Ok(newer(&app)
        .await?
        .map(|u| UpdateInfo { version: u.version }))
}

/// Descarga, comprueba la firma y lanza el instalador, que cierra la app.
#[tauri::command]
pub async fn update_install(app: AppHandle, state: State<'_, AppState>) -> AppResult<()> {
    let Some(update) = newer(&app).await? else {
        return Ok(());
    };
    let received = AtomicU64::new(0);
    let progress = app.clone();
    let bytes = update
        .download(
            move |chunk, total| {
                let done = received.fetch_add(chunk as u64, Ordering::Relaxed) + chunk as u64;
                let percent = total.map(|t| done * 100 / t.max(1));
                let _ = progress.emit("update://progress", json!(percent));
            },
            || {},
        )
        .await
        .map_err(failed)?;
    // El instalador cierra el proceso sin pasar por la salida normal.
    state.player.flush().await;
    update.install(bytes).map_err(failed)
}
