//! Tus listas de Spotify: cada canción se busca en YouTube Music y se guarda como lista propia.

use futures_util::stream::{self, StreamExt};
use serde::Serialize;
use serde_json::json;
use tauri::{AppHandle, Emitter, State};
use ts_rs::TS;

use crate::app::AppState;
use crate::downloader::{history as dl_history, matching};
use crate::error::{AppError, AppResult};
use crate::library::playlists;
use crate::model::{AudioFormat, Song, Track};
use crate::spotify::{self, SpotifyPlaylist};

/// Búsquedas a la vez: suficientes para ir rápido sin que YouTube frene.
const WORKERS: usize = 4;

#[derive(Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct ImportResult {
    pub playlist_id: u32,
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
        .map(|song| async move {
            let found = matching::find(innertube, &song).await;
            (song, found)
        })
        // `buffered` conserva el orden de la lista.
        .buffered(WORKERS);
    let mut tracks: Vec<Track> = Vec::new();
    let mut missing: Vec<Song> = Vec::new();
    let mut done = 0;
    while let Some((song, found)) = matches.next().await {
        done += 1;
        if let Some(track) = found {
            tracks.push(track);
        } else {
            missing.push(song);
        }
        let _ = app.emit("spotify://import", json!({ "done": done, "total": total }));
    }
    // Registra las canciones no encontradas en el historial/reporte de Descargas.
    if !missing.is_empty() {
        let missing_for_db = missing;
        let _ = state
            .db
            .call(move |c| {
                for song in &missing_for_db {
                    let entry = dl_history::New {
                        song,
                        format: AudioFormat::Mp3,
                        path: "",
                        failed: true,
                        reason: "not_found",
                        date: "",
                    };
                    let _ = dl_history::add(c, &entry);
                }
                Ok(())
            })
            .await;
    }
    if tracks.is_empty() {
        return Err(AppError::NotFound);
    }
    let found = u32::try_from(tracks.len()).unwrap_or(u32::MAX);
    let remote = spotify::list_id(&id);
    let playlist_id = state
        .db
        .call(move |c| {
            playlists::import(c, &remote, &name, &tracks)?;
            let id: u32 = c.query_row(
                "SELECT id FROM playlists WHERE ytmusic_playlist_id = ?1",
                [&remote],
                |r| r.get(0),
            )?;
            Ok(id)
        })
        .await?;
    Ok(ImportResult {
        playlist_id,
        found,
        total: u32::try_from(total).unwrap_or(u32::MAX),
    })
}
