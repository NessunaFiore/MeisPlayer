use tauri::State;

use crate::app::AppState;
use crate::error::{AppError, AppResult};
use crate::model::{Entry, Page, Section, Track, TrackRef};

/// Con cuenta: el inicio tal cual. Sin cuenta: historial local y novedades.
#[tauri::command]
pub async fn explore_home(state: State<'_, AppState>) -> AppResult<Page> {
    let status = state.session.status();
    if status.connected && !status.expired {
        return state.innertube.home().await;
    }
    let mut local = state.db.call(crate::history::sections).await?;
    match state.innertube.explore().await {
        Ok(page) => local.extend(page.sections),
        // Sin conexión queda al menos el historial.
        Err(error) if local.is_empty() => return Err(error),
        Err(error) => tracing::warn!(%error, "Explorar sin datos remotos"),
    }
    Ok(Page {
        sections: local,
        ..Page::default()
    })
}

#[tauri::command]
pub async fn explore_browse(
    state: State<'_, AppState>,
    id: String,
    params: Option<String>,
) -> AppResult<Page> {
    state.innertube.collection(&id, params.as_deref()).await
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
    state.player.apply(|c| c.replace(tracks, 0, true));
    Ok(())
}
