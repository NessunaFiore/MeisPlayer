use std::path::PathBuf;

use tauri::State;

use crate::app::AppState;
use crate::error::AppResult;
use crate::lyrics;
use crate::model::{LyricsDoc, Track};

#[tauri::command]
pub async fn lyrics_get(state: State<'_, AppState>, track: Track) -> AppResult<Option<LyricsDoc>> {
    if let Some(found) = lyrics::discover(&state.lyrics, &track).await {
        return Ok(Some(found));
    }
    // La búsqueda en internet solo si el usuario la activó.
    if state.db.call(crate::settings::load).await?.lyrics_online {
        let http = &state.downloads.tools.http;
        return Ok(lyrics::search(&state.lyrics, http, &track).await);
    }
    Ok(None)
}

#[tauri::command]
pub async fn lyrics_search(
    state: State<'_, AppState>,
    track: Track,
) -> AppResult<Option<LyricsDoc>> {
    let http = &state.downloads.tools.http;
    Ok(lyrics::search(&state.lyrics, http, &track).await)
}

#[tauri::command]
pub async fn lyrics_import(
    state: State<'_, AppState>,
    track: Track,
    path: PathBuf,
) -> AppResult<LyricsDoc> {
    lyrics::import(&state.lyrics, &track, &path)
}

/// Un archivo soltado sobre la letra: llega su contenido, no su ruta.
#[tauri::command]
pub async fn lyrics_import_bytes(
    state: State<'_, AppState>,
    track: Track,
    data: Vec<u8>,
) -> AppResult<LyricsDoc> {
    lyrics::import_bytes(&state.lyrics, &track, &data)
}

#[tauri::command]
pub async fn lyrics_save(
    state: State<'_, AppState>,
    track: Track,
    doc: LyricsDoc,
) -> AppResult<()> {
    lyrics::save_offset(&state.lyrics, &track, &doc)
}
