use tauri::State;

use crate::app::AppState;
use crate::error::AppResult;

#[tauri::command]
pub async fn history_count(state: State<'_, AppState>) -> AppResult<u32> {
    state.db.call(crate::history::count).await
}

#[tauri::command]
pub async fn history_clear(state: State<'_, AppState>) -> AppResult<()> {
    state.db.call(crate::history::clear).await
}
