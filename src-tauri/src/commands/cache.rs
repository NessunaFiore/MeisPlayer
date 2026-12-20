use tauri::State;

use crate::app::AppState;
use crate::cache::CacheStats;
use crate::error::AppResult;

#[tauri::command]
pub async fn cache_stats(state: State<'_, AppState>) -> AppResult<CacheStats> {
    state.cache.stats().await
}

#[tauri::command]
pub async fn cache_clear(state: State<'_, AppState>) -> AppResult<CacheStats> {
    state.cache.clear(state.media.pinned()).await?;
    state.cache.stats().await
}
