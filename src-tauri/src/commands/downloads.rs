use tauri::State;

use crate::app::AppState;
use crate::downloader::{batch, history, links};
use crate::error::{AppError, AppResult};
use crate::model::{Batch, DownloadOptions, DownloadRecord, Origin, Song, Track, TrackRef};

#[tauri::command]
pub fn download_state(state: State<'_, AppState>) -> Batch {
    state.downloads.snapshot()
}

/// Un enlace de Spotify o YouTube sustituye la lista.
#[tauri::command]
pub async fn download_add(state: State<'_, AppState>, input: String) -> AppResult<Batch> {
    let input = input.trim();
    let tools = &state.downloads.tools;
    let songs = if let Some(resource) = crate::spotify::parse(input) {
        crate::spotify::songs(&tools.http, &state.spotify, &resource).await?
    } else if links::is_youtube(input) {
        let cookies = tools.session.cookie_file()?;
        let jar = cookies.as_ref().map(|c| c.path());
        links::youtube(&tools.ytdlp, input, jar).await?
    } else {
        return Err(AppError::InvalidInput("enlace no reconocido"));
    };
    state.downloads.change(|b| batch::add(b, songs, true)).await
}

/// Desde la búsqueda web: se añade al final, ya identificada.
#[tauri::command]
pub async fn download_add_track(state: State<'_, AppState>, track: Track) -> AppResult<Batch> {
    let TrackRef::Stream { video_id } = &track.source else {
        return Err(AppError::InvalidInput("solo canciones en línea"));
    };
    let song = Song {
        title: track.title.clone(),
        artist: track.artists.join(", "),
        album: track.album.clone().unwrap_or_default(),
        duration_ms: track.duration_ms.unwrap_or(0),
        cover_url: track.cover_url.clone(),
        video_id: Some(video_id.clone()),
        link: format!("https://www.youtube.com/watch?v={video_id}"),
        origin: Origin::Search,
        ..Song::default()
    };
    state
        .downloads
        .change(|b| batch::add(b, vec![song], false))
        .await
}

#[tauri::command]
pub async fn download_select(
    state: State<'_, AppState>,
    ids: Vec<u32>,
    selected: bool,
) -> AppResult<Batch> {
    state
        .downloads
        .change(|b| {
            for job in b.jobs.iter_mut().filter(|j| ids.contains(&j.id)) {
                job.selected = selected;
            }
            Ok(())
        })
        .await
}

/// Portada de una fila que la página pública no trajo, para verla antes de bajar.
#[tauri::command]
pub async fn download_preview(state: State<'_, AppState>, id: u32) -> AppResult<()> {
    let link = state
        .downloads
        .snapshot()
        .jobs
        .into_iter()
        .find(|j| j.id == id && j.song.cover_url.is_none() && j.song.origin == Origin::Spotify)
        .map(|j| j.song.link);
    let Some(link) = link else {
        return Ok(());
    };
    if let Some(cover) = crate::spotify::cover(&state.downloads.tools.http, &link).await {
        state
            .downloads
            .change(|b| {
                if let Some(job) = b
                    .jobs
                    .iter_mut()
                    .find(|j| j.id == id && j.song.link == link)
                {
                    job.song.cover_url = Some(cover);
                }
                Ok(())
            })
            .await?;
    }
    Ok(())
}

#[tauri::command]
pub async fn download_start(
    state: State<'_, AppState>,
    options: DownloadOptions,
) -> AppResult<Batch> {
    state.downloads.start(options).await
}

#[tauri::command]
pub async fn download_pause(state: State<'_, AppState>) -> AppResult<Batch> {
    state.downloads.pause().await
}

#[tauri::command]
pub async fn download_resume(state: State<'_, AppState>) -> AppResult<Batch> {
    state.downloads.unpause().await
}

#[tauri::command]
pub async fn download_stop(state: State<'_, AppState>) -> AppResult<Batch> {
    state.downloads.stop().await
}

#[tauri::command]
pub async fn download_clear(state: State<'_, AppState>) -> AppResult<Batch> {
    state
        .downloads
        .change(|b| batch::add(b, Vec::new(), true))
        .await
}

#[tauri::command]
pub async fn download_history(state: State<'_, AppState>) -> AppResult<Vec<DownloadRecord>> {
    state.db.call(history::list).await
}

/// Sin `id`, vacía el historial. Los archivos no se tocan.
#[tauri::command]
pub async fn download_history_remove(state: State<'_, AppState>, id: Option<i64>) -> AppResult<()> {
    state.db.call(move |c| history::remove(c, id)).await
}

#[tauri::command]
pub async fn download_retry(state: State<'_, AppState>, id: i64) -> AppResult<Batch> {
    let song = state.db.call(move |c| history::song(c, id)).await?;
    state
        .downloads
        .change(|b| batch::add(b, vec![song], false))
        .await
}
