use tauri::State;

use crate::app::AppState;
use crate::error::{AppError, AppResult};
use crate::history::ARTISTS;
use crate::model::{Entry, Page, PageChunk, Section, Track, TrackRef};

/// Primero, «Tus artistas». Después, con cuenta: el inicio tal cual; sin cuenta: historial local y novedades.
#[tauri::command]
pub async fn explore_home(state: State<'_, AppState>) -> AppResult<Page> {
    let status = state.session.status();
    let mut sections = state.db.call(crate::history::sections).await?;
    let connected = status.connected && !status.expired;
    let remote = if connected {
        state.innertube.home().await
    } else {
        state.innertube.explore().await
    };
    match remote {
        Ok(page) => {
            if connected {
                // El inicio de la cuenta ya trae lo suyo.
                sections.retain(|s| s.title_key.as_deref() == Some(ARTISTS));
            }
            sections.extend(page.sections);
        }
        // Sin conexión queda al menos el historial.
        Err(error) if sections.is_empty() => return Err(error),
        Err(error) => tracing::warn!(%error, "Explorar sin datos remotos"),
    }
    Ok(Page {
        sections,
        ..Page::default()
    })
}

#[tauri::command]
pub async fn explore_browse(
    state: State<'_, AppState>,
    id: String,
    params: Option<String>,
) -> AppResult<Page> {
    state
        .innertube
        .collection_first(&id, params.as_deref())
        .await
}

#[tauri::command]
pub async fn explore_more(state: State<'_, AppState>, token: String) -> AppResult<PageChunk> {
    state.innertube.continuation_chunk(&token).await
}

/// La página de un artista del que solo se sabe el nombre. Sin secciones: no se encontró.
#[tauri::command]
pub async fn explore_artist(state: State<'_, AppState>, name: String) -> AppResult<Page> {
    match crate::artists::artist(&state.innertube, &name).await? {
        Some(found) => {
            let mut page = state
                .innertube
                .collection(&found.id, found.params.as_deref())
                .await?;
            page.cover_url = page.cover_url.or(found.cover_url);
            Ok(page)
        }
        None => Ok(Page::default()),
    }
}

/// Pistas de una mezcla o radio.
#[tauri::command]
pub async fn explore_mix(state: State<'_, AppState>, id: String) -> AppResult<Page> {
    let items = state.innertube.radio(&id).await?;
    Ok(Page {
        sections: vec![Section {
            items: items
                .into_iter()
                .map(|track| Entry::Track { track })
                .collect(),
            ..Section::default()
        }],
        ..Page::default()
    })
}

#[tauri::command]
pub async fn queue_start_radio(state: State<'_, AppState>, track: Track) -> AppResult<()> {
    let TrackRef::Stream { video_id } = &track.source else {
        return Err(AppError::InvalidInput(
            "la radio necesita una canción en línea",
        ));
    };
    let mut tracks = state.innertube.radio(&format!("RDAMVM{video_id}")).await?;
    tracks.retain(|other| other.id != track.id);
    tracks.insert(0, track);
    if !state.link.play_there(&tracks) {
        state.player.apply(|c| c.replace(tracks, 0, true));
    }
    Ok(())
}
