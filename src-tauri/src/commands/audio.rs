//! Informes del motor de audio de la ventana.

use tauri::State;

use crate::app::AppState;
use crate::error::AppResult;
use crate::model::PlayerStatus;

#[tauri::command]
pub async fn audio_ready(state: State<'_, AppState>) -> AppResult<()> {
    state.player.apply(|c| c.ready());
    Ok(())
}

#[tauri::command]
pub async fn audio_report(
    state: State<'_, AppState>,
    generation: u32,
    status: PlayerStatus,
    position_ms: u32,
    duration_ms: Option<u32>,
) -> AppResult<()> {
    state
        .player
        .apply(|c| c.report(generation, status, position_ms, duration_ms));
    Ok(())
}

#[tauri::command]
pub async fn audio_ended(state: State<'_, AppState>, generation: u32) -> AppResult<()> {
    state.player.apply(|c| c.ended(generation));
    Ok(())
}

#[tauri::command]
pub async fn audio_failed(state: State<'_, AppState>, generation: u32) -> AppResult<()> {
    state.player.fail(generation);
    Ok(())
}
