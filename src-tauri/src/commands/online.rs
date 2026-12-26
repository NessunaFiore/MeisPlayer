//! Comandos de la party online.

use tauri::State;

use crate::app::AppState;
use crate::error::AppResult;
use crate::online::{Me, OnlineStatus, Request};

#[tauri::command]
pub async fn online_status(state: State<'_, AppState>) -> AppResult<OnlineStatus> {
    Ok(state.online.status())
}

/// Tu nombre en la sala y, solo si lo permites, la foto de tu perfil de YouTube.
fn me(state: &AppState, name: String, photo: bool) -> Me {
    let photo = state.session.status().photo_url.filter(|_| photo);
    Me { name, photo }
}

#[tauri::command]
pub async fn online_create(state: State<'_, AppState>, name: String, photo: bool) -> AppResult<()> {
    state.party.stop();
    state.online.create(me(&state, name, photo)).await
}

#[tauri::command]
pub async fn online_join(
    state: State<'_, AppState>,
    code: String,
    name: String,
    photo: bool,
) -> AppResult<()> {
    state.party.stop();
    state.online.join(&code, me(&state, name, photo)).await
}

#[tauri::command]
pub async fn online_ask(state: State<'_, AppState>, request: Request) -> AppResult<()> {
    state.online.ask(request)
}

#[tauri::command]
pub async fn online_leave(state: State<'_, AppState>) -> AppResult<()> {
    state.online.leave();
    Ok(())
}
