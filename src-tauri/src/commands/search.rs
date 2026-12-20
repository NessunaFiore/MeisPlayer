use tauri::State;

use crate::app::AppState;
use crate::error::AppResult;
use crate::model::{Track, TrackRef};

#[tauri::command]
pub async fn search_tracks(
    state: State<'_, AppState>,
    query: String,
    limit: usize,
) -> AppResult<Vec<Track>> {
    let query = query.trim();
    if query.is_empty() {
        return Ok(Vec::new());
    }
    let mut tracks = state.innertube.search_songs(query).await?;
    tracks.truncate(limit);
    Ok(tracks)
}

/// Prepara el audio remoto antes de que se pida.
#[tauri::command]
pub async fn stream_warm(state: State<'_, AppState>, track: Track) -> AppResult<()> {
    if matches!(track.source, TrackRef::Stream { .. }) {
        state.resolver.warm(&track).await?;
    }
    Ok(())
}
