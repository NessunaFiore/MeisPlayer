use tauri::State;

use crate::app::AppState;
use crate::error::{AppError, AppResult};
use crate::model::{QueueSnapshot, RepeatMode, Track};
use crate::player::{Controller, Effect, PlayQueue};

fn act(state: &AppState, action: impl FnOnce(&mut Controller) -> Vec<Effect>) -> AppResult<()> {
    state.player.apply(action);
    Ok(())
}

fn edit(state: &AppState, change: impl FnOnce(&mut PlayQueue)) -> AppResult<()> {
    act(state, |c| c.edit(change))
}

#[tauri::command]
pub async fn queue_snapshot(state: State<'_, AppState>) -> AppResult<QueueSnapshot> {
    Ok(state.player.read(Controller::snapshot))
}

#[tauri::command]
pub async fn queue_replace(
    state: State<'_, AppState>,
    tracks: Vec<Track>,
    start_index: usize,
    autoplay: bool,
) -> AppResult<()> {
    act(&state, |c| c.replace(tracks, start_index, autoplay))
}

#[tauri::command]
pub async fn queue_play_now(state: State<'_, AppState>, track: Track) -> AppResult<()> {
    act(&state, |c| c.play_now(track))
}

/// Suenan a continuación, en el orden en que se piden.
#[tauri::command]
pub async fn queue_add(state: State<'_, AppState>, tracks: Vec<Track>) -> AppResult<()> {
    edit(&state, |q| q.play_next(tracks))
}

#[tauri::command]
pub async fn queue_remove(state: State<'_, AppState>, item_id: String) -> AppResult<()> {
    edit(&state, |q| {
        q.remove(&item_id);
    })
}

#[tauri::command]
pub async fn queue_move(
    state: State<'_, AppState>,
    item_id: String,
    to_index: usize,
) -> AppResult<()> {
    edit(&state, |q| {
        q.move_item(&item_id, to_index);
    })
}

#[tauri::command]
pub async fn queue_jump(state: State<'_, AppState>, item_id: String) -> AppResult<()> {
    act(&state, |c| c.jump(&item_id))
}

/// Suena una de las parecidas que esperaban tras la cola.
#[tauri::command]
pub async fn queue_play_suggestion(state: State<'_, AppState>, track_id: String) -> AppResult<()> {
    act(&state, |c| c.play_suggestion(&track_id))
}

/// Quita una canción de las recomendaciones pendientes tras la cola.
#[tauri::command]
pub async fn queue_remove_suggestion(
    state: State<'_, AppState>,
    track_id: String,
) -> AppResult<()> {
    act(&state, |c| c.remove_suggestion(&track_id))
}

#[tauri::command]
pub async fn queue_clear(state: State<'_, AppState>) -> AppResult<()> {
    edit(&state, PlayQueue::clear)
}

#[tauri::command]
pub async fn queue_set_shuffle(state: State<'_, AppState>, on: bool) -> AppResult<()> {
    edit(&state, |q| q.set_shuffle(on))
}

#[tauri::command]
pub async fn queue_set_repeat(state: State<'_, AppState>, mode: RepeatMode) -> AppResult<()> {
    edit(&state, |q| q.set_repeat(mode))
}

#[tauri::command]
pub async fn queue_open_files(state: State<'_, AppState>, paths: Vec<String>) -> AppResult<()> {
    let tracks = crate::library::local_tracks(paths).await;
    if tracks.is_empty() {
        return Err(AppError::InvalidInput("no hay audio en la selección"));
    }
    act(&state, |c| c.replace(tracks, 0, true))
}
