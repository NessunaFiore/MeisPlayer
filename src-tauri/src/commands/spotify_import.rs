//! Tus listas de Spotify: cada canción se busca en YouTube Music y se guarda como lista propia.

use std::sync::atomic::{AtomicBool, Ordering};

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

static IMPORTING: AtomicBool = AtomicBool::new(false);

struct ImportGuard;

impl Drop for ImportGuard {
    fn drop(&mut self) {
        IMPORTING.store(false, Ordering::Release);
    }
}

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
    cover_url: Option<String>,
) -> AppResult<ImportResult> {
    if IMPORTING
        .compare_exchange(false, true, Ordering::AcqRel, Ordering::Acquire)
        .is_err()
    {
        return Err(AppError::RateLimited);
    }
    let _guard = ImportGuard;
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
    // Conserva la portada original de la playlist de Spotify si tiene una.
    if let Some(url) = cover_url.filter(|u| u.starts_with("https://")) {
        if let Ok(resp) = state.downloads.tools.http.get(&url).send().await {
            if resp.status().is_success() {
                if let Ok(bytes) = resp.bytes().await {
                    let _ = std::fs::create_dir_all(&state.playlist_covers);
                    let file_name = format!("spotify_{playlist_id}.jpg");
                    if std::fs::write(state.playlist_covers.join(&file_name), &bytes).is_ok() {
                        let _ = state
                            .db
                            .call(move |c| playlists::set_cover(c, playlist_id, Some(&file_name)))
                            .await;
                    }
                }
            }
        }
    }
    Ok(ImportResult {
        playlist_id,
        found,
        total: u32::try_from(total).unwrap_or(u32::MAX),
    })
}
