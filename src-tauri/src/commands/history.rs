use tauri::State;

use crate::app::AppState;
use crate::error::AppResult;

#[tauri::command]
pub async fn history_count(state: State<'_, AppState>) -> AppResult<u32> {
    state.db.call(crate::history::count).await
}

#[tauri::command]
pub async fn history_clear(state: State<'_, AppState>) -> AppResult<()> {
    state
        .db
        .call(|c| {
            crate::history::clear(c)?;
            let now = std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .map_or(0, |d| i64::try_from(d.as_secs()).unwrap_or(i64::MAX));
            crate::sync::forget_history(c, now)
        })
        .await
}
