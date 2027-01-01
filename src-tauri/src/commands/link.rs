//! Comandos de la vinculación con el teléfono.

use tauri::State;

use crate::app::AppState;
use crate::error::AppResult;
use crate::link::{forget, Action, LinkStatus};

#[tauri::command]
pub async fn link_status(state: State<'_, AppState>) -> AppResult<LinkStatus> {
    Ok(state.link.status())
}

#[tauri::command]
pub async fn link_pair(state: State<'_, AppState>, on: bool) -> AppResult<()> {
    if on {
        return state.link.start_pairing();
    }
    state.link.stop_pairing();
    Ok(())
}

#[tauri::command]
pub async fn link_forget(state: State<'_, AppState>, device: String) -> AppResult<()> {
    state.link.forget(&device)?;
    state.db.call(move |c| forget(c, &device)).await
}

#[tauri::command]
pub async fn link_command(
    state: State<'_, AppState>,
    device: String,
    action: Action,
    value: Option<f64>,
) -> AppResult<()> {
    state.link.command(&device, action, value)
}

/// Seguir en el teléfono.
#[tauri::command]
pub async fn link_push(state: State<'_, AppState>, device: String) -> AppResult<()> {
    state.link.hand_over(&device)
}

/// Seguir aquí.
#[tauri::command]
pub async fn link_pull(state: State<'_, AppState>, device: String) -> AppResult<()> {
    state.link.pull(&device)
}

/// Pide al teléfono vinculado abrir Wrapped.
#[tauri::command]
pub async fn link_open_wrapped(state: State<'_, AppState>, year: i32) -> AppResult<usize> {
    Ok(state.link.open_wrapped(year))
}
