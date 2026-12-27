//! Comandos del actualizador.

use std::path::PathBuf;

use serde::Serialize;
use tauri::{AppHandle, Emitter, State};
use ts_rs::TS;

use crate::app::AppState;
use crate::error::{AppError, AppResult};
use crate::update;

#[derive(Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct UpdateInfo {
    pub version: String,
}

/// `None` si ya se tiene la última.
#[tauri::command]
pub async fn update_check(state: State<'_, AppState>) -> AppResult<Option<UpdateInfo>> {
    let found = update::newer(&state.updates).await?;
    Ok(found.map(|i| UpdateInfo { version: i.version }))
}

async fn fetch(
    app: &AppHandle,
    state: &AppState,
    installer: &update::Installer,
) -> AppResult<PathBuf> {
    let progress = app.clone();
    update::download(&state.updates, installer, move |percent| {
        let _ = progress.emit("update://progress", percent);
    })
    .await
}

/// Deja el instalador descargado y comprobado, sin instalar nada.
#[tauri::command]
pub async fn update_download(
    app: AppHandle,
    state: State<'_, AppState>,
) -> AppResult<Option<UpdateInfo>> {
    let Some(installer) = update::newer(&state.updates).await? else {
        return Ok(None);
    };
    fetch(&app, &state, &installer).await?;
    Ok(Some(UpdateInfo {
        version: installer.version,
    }))
}

/// Descarga el instalador, si no estaba ya, y se cierra; él sustituye la app sin ventanas y la vuelve a abrir.
#[tauri::command]
pub async fn update_install(app: AppHandle, state: State<'_, AppState>) -> AppResult<()> {
    let Some(installer) = update::newer(&state.updates).await? else {
        return Ok(());
    };
    let path = fetch(&app, &state, &installer).await?;
    state.player.flush().await;
    // En silencio, y volver a abrir al terminar.
    std::process::Command::new(path)
        .args(["/S", "/R", "/UPDATE"])
        .spawn()
        .map_err(|e| AppError::Internal(e.to_string()))?;
    app.exit(0);
    Ok(())
}
