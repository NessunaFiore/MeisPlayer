//! Comandos del actualizador.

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

/// Descarga el instalador, lo abre y cierra la app para que pueda sustituirla.
#[tauri::command]
pub async fn update_install(app: AppHandle, state: State<'_, AppState>) -> AppResult<()> {
    let Some(installer) = update::newer(&state.updates).await? else {
        return Ok(());
    };
    let progress = app.clone();
    let path = update::download(&state.updates, &installer, move |percent| {
        let _ = progress.emit("update://progress", percent);
    })
    .await?;
    state.player.flush().await;
    // Modo pasivo, sin asistente, y volver a abrir al terminar.
    std::process::Command::new(path)
        .args(["/P", "/R", "/UPDATE"])
        .spawn()
        .map_err(|e| AppError::Internal(e.to_string()))?;
    app.exit(0);
    Ok(())
}
