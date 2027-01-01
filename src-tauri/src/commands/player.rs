use tauri::State;

use crate::app::AppState;
use crate::error::AppResult;
use crate::link::Action;
use crate::model::PlayerState;
use crate::player::{Controller, Effect};

fn act(state: &AppState, action: impl FnOnce(&mut Controller) -> Vec<Effect>) -> AppResult<()> {
    state.player.apply(action);
    Ok(())
}

/// Si la música está en el teléfono, la orden va para él.
fn steer(
    state: &AppState,
    there: (Action, Option<f64>),
    here: impl FnOnce(&mut Controller) -> Vec<Effect>,
) -> AppResult<()> {
    if state.link.steer(there.0, there.1) {
        return Ok(());
    }
    act(state, here)
}

#[tauri::command]
pub async fn player_state(state: State<'_, AppState>) -> AppResult<PlayerState> {
    Ok(state.player.read(Controller::state))
}

#[tauri::command]
pub async fn player_play(state: State<'_, AppState>) -> AppResult<()> {
    steer(&state, (Action::Play, None), Controller::play)
}

#[tauri::command]
pub async fn player_pause(state: State<'_, AppState>) -> AppResult<()> {
    steer(&state, (Action::Pause, None), Controller::pause)
}

#[tauri::command]
pub async fn player_toggle(state: State<'_, AppState>) -> AppResult<()> {
    state.toggle();
    Ok(())
}

#[tauri::command]
pub async fn player_stop(state: State<'_, AppState>) -> AppResult<()> {
    act(&state, Controller::stop)
}

#[tauri::command]
pub async fn player_next(state: State<'_, AppState>) -> AppResult<()> {
    steer(&state, (Action::Next, None), Controller::next)
}

#[tauri::command]
pub async fn player_previous(state: State<'_, AppState>) -> AppResult<()> {
    steer(&state, (Action::Previous, None), Controller::previous)
}

#[tauri::command]
pub async fn player_seek(state: State<'_, AppState>, position_ms: u32) -> AppResult<()> {
    let there = (Action::Seek, Some(f64::from(position_ms)));
    steer(&state, there, |c| c.seek(position_ms))
}

#[tauri::command]
pub async fn player_set_volume(state: State<'_, AppState>, value: f32) -> AppResult<()> {
    let there = (Action::Volume, Some(f64::from(value)));
    steer(&state, there, |c| c.set_volume(value))
}

#[tauri::command]
pub async fn player_set_muted(state: State<'_, AppState>, muted: bool) -> AppResult<()> {
    let there = (Action::Volume, Some(if muted { 0.0 } else { 0.5 }));
    steer(&state, there, |c| c.set_muted(muted))
}
