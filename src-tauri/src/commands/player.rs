use tauri::State;

use crate::app::AppState;
use crate::error::AppResult;
use crate::model::PlayerState;
use crate::player::{Controller, Effect};

fn act(state: &AppState, action: impl FnOnce(&mut Controller) -> Vec<Effect>) -> AppResult<()> {
    state.player.apply(action);
    Ok(())
}

#[tauri::command]
pub async fn player_state(state: State<'_, AppState>) -> AppResult<PlayerState> {
    Ok(state.player.read(Controller::state))
}

#[tauri::command]
pub async fn player_play(state: State<'_, AppState>) -> AppResult<()> {
    act(&state, Controller::play)
}

#[tauri::command]
pub async fn player_pause(state: State<'_, AppState>) -> AppResult<()> {
    act(&state, Controller::pause)
}

#[tauri::command]
pub async fn player_toggle(state: State<'_, AppState>) -> AppResult<()> {
    act(&state, Controller::toggle)
}

#[tauri::command]
pub async fn player_stop(state: State<'_, AppState>) -> AppResult<()> {
    act(&state, Controller::stop)
}

#[tauri::command]
pub async fn player_next(state: State<'_, AppState>) -> AppResult<()> {
    act(&state, Controller::next)
}

#[tauri::command]
pub async fn player_previous(state: State<'_, AppState>) -> AppResult<()> {
    act(&state, Controller::previous)
}

#[tauri::command]
pub async fn player_seek(state: State<'_, AppState>, position_ms: u32) -> AppResult<()> {
    act(&state, |c| c.seek(position_ms))
}

#[tauri::command]
pub async fn player_set_volume(state: State<'_, AppState>, value: f32) -> AppResult<()> {
    act(&state, |c| c.set_volume(value))
}

#[tauri::command]
pub async fn player_set_muted(state: State<'_, AppState>, muted: bool) -> AppResult<()> {
    act(&state, |c| c.set_muted(muted))
}
