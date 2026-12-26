//! Comandos del modo Party.

use tauri::{AppHandle, State};
use tauri_plugin_opener::OpenerExt;

use crate::app::AppState;
use crate::error::{AppError, AppResult};
use crate::party::PartyStatus;

#[tauri::command]
pub async fn party_status(state: State<'_, AppState>) -> AppResult<PartyStatus> {
    Ok(state.party.status())
}

#[tauri::command]
pub async fn party_start(state: State<'_, AppState>) -> AppResult<()> {
    state.party.start().await
}

#[tauri::command]
pub async fn party_stop(state: State<'_, AppState>) -> AppResult<()> {
    state.party.stop();
    Ok(())
}

/// Abre en el navegador la party de un dispositivo vinculado.
#[tauri::command]
pub async fn party_open(
    app: AppHandle,
    state: State<'_, AppState>,
    device: String,
) -> AppResult<()> {
    let devices = state.link.status().devices;
    let url = devices
        .into_iter()
        .find(|d| d.id == device)
        .and_then(|d| d.playback?.party)
        .filter(|url| url.starts_with("http://"))
        .ok_or(AppError::NotFound)?;
    app.opener()
        .open_url(url, None::<&str>)
        .map_err(|e| AppError::Internal(e.to_string()))
}
