use tauri::{AppHandle, State};
use tauri_plugin_opener::OpenerExt;

use crate::app::AppState;
use crate::error::{AppError, AppResult};
use crate::model::{SpotifyMode, SpotifyStatus};

#[tauri::command]
pub async fn spotify_status(state: State<'_, AppState>) -> AppResult<SpotifyStatus> {
    Ok(state.spotify.status().await)
}

#[tauri::command]
pub async fn spotify_set_mode(
    state: State<'_, AppState>,
    mode: SpotifyMode,
) -> AppResult<SpotifyStatus> {
    state.spotify.set_mode(mode).await?;
    Ok(state.spotify.status().await)
}

#[tauri::command]
pub async fn spotify_set_keys(
    state: State<'_, AppState>,
    client_id: String,
    client_secret: String,
) -> AppResult<SpotifyStatus> {
    state.spotify.set_keys(&client_id, &client_secret).await?;
    Ok(state.spotify.status().await)
}

#[tauri::command]
pub async fn spotify_authorize(
    app: AppHandle,
    state: State<'_, AppState>,
) -> AppResult<SpotifyStatus> {
    let http = &state.downloads.tools.http;
    state
        .spotify
        .authorize(http, |url| {
            app.opener()
                .open_url(url, None::<&str>)
                .map_err(|_| AppError::Internal("no se pudo abrir el navegador".to_owned()))
        })
        .await?;
    Ok(state.spotify.status().await)
}

#[tauri::command]
pub async fn spotify_forget(state: State<'_, AppState>) -> AppResult<SpotifyStatus> {
    state.spotify.forget().await?;
    Ok(state.spotify.status().await)
}

/// Actualiza la copia propia de yt-dlp y devuelve su versión.
#[tauri::command]
pub async fn ytdlp_update(state: State<'_, AppState>) -> AppResult<String> {
    state.downloads.tools.ytdlp.update().await
}
