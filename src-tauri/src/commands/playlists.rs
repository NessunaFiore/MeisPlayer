use tauri::State;

use std::path::PathBuf;

use crate::app::AppState;
use crate::error::{AppError, AppResult};
use crate::library::playlists::{self, PlaylistSummary};
use crate::library::{covers, export};
use crate::model::{Collection, Entry, Track};

#[tauri::command]
pub async fn account_playlists(state: State<'_, AppState>) -> AppResult<Vec<Collection>> {
    if !state.session.status().connected {
        return Ok(Vec::new());
    }
    state.innertube.library_playlists().await
}

#[tauri::command]
pub async fn playlist_import(
    state: State<'_, AppState>,
    id: String,
    name: String,
) -> AppResult<()> {
    let page = state.innertube.collection(&id, None).await?;
    let tracks: Vec<Track> = page
        .sections
        .into_iter()
        .take(1)
        .flat_map(|section| section.items)
        .filter_map(|entry| match entry {
            Entry::Track { track } => Some(track),
            Entry::Collection { .. } => None,
        })
        .collect();
    if tracks.is_empty() {
        return Err(AppError::NotFound);
    }
    state
        .db
        .call(move |c| playlists::import(c, &id, &name, &tracks))
        .await
}

#[tauri::command]
pub async fn playlists_list(state: State<'_, AppState>) -> AppResult<Vec<PlaylistSummary>> {
    let covers = state.playlist_covers.clone();
    state.db.call(move |c| playlists::list(c, &covers)).await
}

#[tauri::command]
pub async fn playlist_tracks(state: State<'_, AppState>, id: u32) -> AppResult<Vec<Track>> {
    state.db.call(move |c| playlists::tracks(c, id)).await
}

#[tauri::command]
pub async fn playlist_delete(state: State<'_, AppState>, id: u32) -> AppResult<()> {
    state.db.call(move |c| playlists::delete(c, id)).await
}

#[tauri::command]
pub async fn playlist_create(state: State<'_, AppState>, name: String) -> AppResult<u32> {
    state.db.call(move |c| playlists::create(c, &name)).await
}

#[tauri::command]
pub async fn playlist_rename(state: State<'_, AppState>, id: u32, name: String) -> AppResult<()> {
    state
        .db
        .call(move |c| playlists::rename(c, id, &name))
        .await
}

#[tauri::command]
pub async fn playlist_add(
    state: State<'_, AppState>,
    id: u32,
    tracks: Vec<Track>,
) -> AppResult<()> {
    state.db.call(move |c| playlists::add(c, id, tracks)).await
}

#[tauri::command]
pub async fn playlist_remove(
    state: State<'_, AppState>,
    id: u32,
    track_id: String,
) -> AppResult<()> {
    state
        .db
        .call(move |c| playlists::remove(c, id, &track_id))
        .await
}

#[tauri::command]
pub async fn playlist_move(
    state: State<'_, AppState>,
    id: u32,
    from: usize,
    to: usize,
) -> AppResult<()> {
    state
        .db
        .call(move |c| playlists::move_track(c, id, from, to))
        .await
}

/// Guarda una copia cuadrada de la imagen elegida; sin imagen, quita la portada.
#[tauri::command]
pub async fn playlist_set_cover(
    state: State<'_, AppState>,
    id: u32,
    path: Option<PathBuf>,
) -> AppResult<()> {
    let file = match path {
        None => None,
        Some(source) => {
            std::fs::create_dir_all(&state.playlist_covers)?;
            // El nombre cambia en cada elección para que no se vea la imagen anterior.
            let name = format!("{id}-{}.jpg", fastrand::u32(..));
            let target = state.playlist_covers.join(&name);
            if !covers::square(&source, &target, 512).await? {
                return Err(AppError::InvalidInput("la imagen no se pudo leer"));
            }
            Some(name)
        }
    };
    state
        .db
        .call(move |c| playlists::set_cover(c, id, file.as_deref()))
        .await
}

#[tauri::command]
pub async fn favorite_toggle(state: State<'_, AppState>, track: Track) -> AppResult<bool> {
    state
        .db
        .call(move |c| playlists::toggle_favorite(c, track))
        .await
}

#[tauri::command]
pub async fn playlist_export(
    state: State<'_, AppState>,
    id: u32,
    name: String,
    target: PathBuf,
) -> AppResult<()> {
    let tracks = state.db.call(move |c| playlists::tracks(c, id)).await?;
    let covers = state.covers.clone();
    tokio::task::spawn_blocking(move || export::write(&target, &name, &tracks, &covers))
        .await
        .map_err(|e| AppError::Internal(e.to_string()))?
}
