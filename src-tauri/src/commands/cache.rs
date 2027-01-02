use tauri::{AppHandle, Manager, State};

use crate::app::AppState;
use crate::cache::CacheStats;
use crate::error::AppResult;
use crate::model::{Track, TrackRef};

#[tauri::command]
pub async fn cache_stats(state: State<'_, AppState>) -> AppResult<CacheStats> {
    state.cache.stats().await
}

#[tauri::command]
pub async fn cache_clear(state: State<'_, AppState>) -> AppResult<CacheStats> {
    state.cache.clear(state.media.pinned()).await?;
    state.cache.stats().await
}

/// Lista dinámica «Sin conexión»: pistas en línea guardadas al 100 % en la caché local.
#[tauri::command]
pub async fn cache_tracks(state: State<'_, AppState>) -> AppResult<Vec<Track>> {
    offline_tracks(&state).await
}

async fn offline_tracks(state: &AppState) -> AppResult<Vec<Track>> {
    let keys = state.cache.cached_keys().await?;
    if keys.is_empty() {
        return Ok(Vec::new());
    }
    let recent = state
        .db
        .call(|c| crate::history::recent_tracks(c, 500))
        .await?;
    Ok(recent
        .into_iter()
        .filter(|track| {
            matches!(track.source, TrackRef::Stream { .. })
                && keys.contains(&crate::streaming::proxy::track_key(track))
        })
        .collect())
}

/// Guarda las portadas de «Sin conexión», para verlas con un tema sin internet.
pub async fn keep_covers(app: AppHandle) {
    let state = app.state::<AppState>();
    let (http, dir) = (state.downloads.tools.http.clone(), state.web_covers.clone());
    crate::library::web_covers::keep(http, dir, || async {
        let tracks = offline_tracks(&app.state::<AppState>()).await?;
        Ok(tracks
            .into_iter()
            .filter_map(|track| track.cover_url)
            .filter(|url| url.starts_with("https://"))
            .collect())
    })
    .await;
}
