use tauri::State;

use crate::app::AppState;
use crate::downloader::{batch, history, links};
use crate::error::{AppError, AppResult};
use crate::model::{
    Batch, DownloadOptions, DownloadRecord, ListRef, Origin, Song, Track, TrackRef,
};

#[tauri::command]
pub fn download_state(state: State<'_, AppState>) -> Batch {
    state.downloads.snapshot()
}

#[tauri::command]
pub fn download_has(state: State<'_, AppState>, video_id: String) -> bool {
    state.downloads.has(&video_id)
}

/// Las canciones de un enlace de Spotify o YouTube, encima de las que ya había.
#[tauri::command]
pub async fn download_add(state: State<'_, AppState>, input: String) -> AppResult<Batch> {
    let input = input.trim();
    let tools = &state.downloads.tools;
    let (songs, list) = if let Some(resource) = crate::spotify::parse(input) {
        let (songs, list) = tokio::join!(
            crate::spotify::songs(&tools.http, &state.spotify, &resource),
            crate::spotify::list_of(&tools.http, &state.spotify, &resource),
        );
        (songs?, list)
    } else if links::is_youtube(input) {
        match links::quick(&state.innertube, input).await {
            Some(found) => found,
            None => {
                let cookies = tools.session.cookie_file()?;
                let jar = cookies.as_ref().map(|c| c.path());
                links::youtube(&tools.ytdlp, input, jar).await?
            }
        }
    } else {
        return Err(AppError::InvalidInput("enlace no reconocido"));
    };
    add(&state, songs, list, None).await
}

fn song(track: Track) -> Option<Song> {
    let TrackRef::Stream { video_id } = track.source else {
        return None;
    };
    Some(Song {
        title: track.title,
        artist: track.artists.join(", "),
        album: track.album.unwrap_or_default(),
        duration_ms: track.duration_ms.unwrap_or(0),
        cover_url: track.cover_url,
        link: format!("https://www.youtube.com/watch?v={video_id}"),
        video_id: Some(video_id),
        origin: Origin::Search,
        ..Song::default()
    })
}

/// Con `options` empieza a bajar; sin ellas, solo queda en la lista.
async fn add(
    state: &AppState,
    songs: Vec<Song>,
    list: Option<ListRef>,
    options: Option<DownloadOptions>,
) -> AppResult<Batch> {
    match options {
        Some(options) => state.downloads.direct(songs, options).await,
        None => {
            state
                .downloads
                .change(|b| {
                    batch::add(b, songs, list.as_ref(), false);
                    Ok(())
                })
                .await
        }
    }
}

/// Canciones en línea, ya identificadas. Las locales se saltan.
#[tauri::command]
pub async fn download_tracks(
    state: State<'_, AppState>,
    tracks: Vec<Track>,
    list: Option<ListRef>,
    options: Option<DownloadOptions>,
) -> AppResult<Batch> {
    let songs: Vec<Song> = tracks.into_iter().filter_map(song).collect();
    if songs.is_empty() {
        return Err(AppError::InvalidInput("solo canciones en línea"));
    }
    add(&state, songs, list, options).await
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
            batch::select(b, &ids, selected);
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
    state.downloads.change(batch::clear).await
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
pub async fn download_retry(
    state: State<'_, AppState>,
    id: i64,
    options: Option<DownloadOptions>,
) -> AppResult<Batch> {
    let song = state.db.call(move |c| history::song(c, id)).await?;
    add(&state, vec![song], None, options).await
}
