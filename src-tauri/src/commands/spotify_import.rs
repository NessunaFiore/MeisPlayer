//! Tus listas de Spotify: cada canción se busca en YouTube Music y se guarda como lista propia.

use futures_util::stream::{self, StreamExt};
use serde::Serialize;
use serde_json::json;
use tauri::{AppHandle, Emitter, State};
use ts_rs::TS;

use crate::app::AppState;
use crate::downloader::matching;
use crate::error::{AppError, AppResult};
use crate::library::playlists;
use crate::model::Track;
use crate::spotify::{self, SpotifyPlaylist};

/// Búsquedas a la vez: suficientes para ir rápido sin que YouTube frene.
const WORKERS: usize = 4;

#[derive(Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct ImportResult {
    pub found: u32,
    pub total: u32,
}

#[tauri::command]
pub async fn spotify_playlists(state: State<'_, AppState>) -> AppResult<Vec<SpotifyPlaylist>> {
    spotify::playlists(&state.downloads.tools.http, &state.spotify).await
}

#[tauri::command]
pub async fn spotify_import(
    app: AppHandle,
    state: State<'_, AppState>,
    id: String,
    name: String,
) -> AppResult<ImportResult> {
    let songs = spotify::playlist_songs(&state.downloads.tools.http, &state.spotify, &id).await?;
    let total = songs.len();
    let innertube = &state.innertube;
    let mut matches = stream::iter(songs)
        .map(|song| async move { matching::find(innertube, &song).await })
        // `buffered` conserva el orden de la lista.
        .buffered(WORKERS);
    let mut tracks: Vec<Track> = Vec::new();
    let mut done = 0;
    while let Some(found) = matches.next().await {
        done += 1;
        tracks.extend(found);
        let _ = app.emit("spotify://import", json!({ "done": done, "total": total }));
    }
    if tracks.is_empty() {
        return Err(AppError::NotFound);
    }
    let result = ImportResult {
        found: u32::try_from(tracks.len()).unwrap_or(u32::MAX),
        total: u32::try_from(total).unwrap_or(u32::MAX),
    };
    let remote = format!("spotify:{id}");
    state
        .db
        .call(move |c| playlists::import(c, &remote, &name, &tracks))
        .await?;
    Ok(result)
}
