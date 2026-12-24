use std::collections::HashMap;

use tauri::State;

use crate::app::AppState;
use crate::error::AppResult;

/// Fotos ya guardadas. Pedirlas también avisa de que la biblioteca puede haber cambiado.
#[tauri::command]
pub async fn artist_photos(state: State<'_, AppState>) -> AppResult<HashMap<String, String>> {
    state.artists.kick();
    state.artists.urls().await
}
