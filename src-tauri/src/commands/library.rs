use std::path::PathBuf;

use tauri::State;

use crate::app::AppState;
use crate::error::{AppError, AppResult};
use crate::library::repo;
use crate::model::Track;

#[tauri::command]
pub async fn library_folders(state: State<'_, AppState>) -> AppResult<Vec<String>> {
    state.db.call(repo::folders).await
}

#[tauri::command]
pub async fn library_add_folder(state: State<'_, AppState>, path: String) -> AppResult<()> {
    if !PathBuf::from(&path).is_dir() {
        return Err(AppError::InvalidInput("la carpeta no existe"));
    }
    let folder = path.clone();
    state.db.call(move |c| repo::add_folder(c, &folder)).await?;
    state.scanner.scan(path).await
}

#[tauri::command]
pub async fn library_remove_folder(state: State<'_, AppState>, path: String) -> AppResult<()> {
    state.db.call(move |c| repo::remove_folder(c, &path)).await
}

#[tauri::command]
pub async fn library_rescan(state: State<'_, AppState>) -> AppResult<()> {
    state.scanner.scan_all().await
}

#[tauri::command]
pub async fn library_songs(state: State<'_, AppState>) -> AppResult<Vec<Track>> {
    let covers = state.covers.clone();
    state
        .db
        .call(move |c| Ok(repo::all(c)?.iter().map(|e| e.track(&covers)).collect()))
        .await
}

/// Quita la canción de la biblioteca; el archivo no se toca.
#[tauri::command]
pub async fn library_remove_track(state: State<'_, AppState>, path: String) -> AppResult<()> {
    state.db.call(move |c| repo::exclude(c, &path)).await
}

/// Abre el Explorador con el archivo seleccionado.
#[tauri::command]
pub async fn show_in_folder(path: String) -> AppResult<()> {
    if !PathBuf::from(&path).exists() {
        return Err(AppError::NotFound);
    }
    tauri_plugin_opener::reveal_item_in_dir(&path).map_err(|e| AppError::Internal(e.to_string()))
}
