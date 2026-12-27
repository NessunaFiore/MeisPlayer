use std::future::Future;
use std::time::Duration;

use tauri::State;

use crate::app::AppState;
use crate::error::AppResult;
use crate::model::{Collection, Entry, Section, Track, TrackRef};

#[tauri::command]
pub async fn search_tracks(
    state: State<'_, AppState>,
    query: String,
    limit: usize,
) -> AppResult<Vec<Track>> {
    let query = query.trim();
    if query.is_empty() {
        return Ok(Vec::new());
    }
    let mut tracks = state.innertube.search_songs(query).await?;
    tracks.truncate(limit);
    Ok(tracks)
}

/// Prepara el audio remoto antes de que se pida.
#[tauri::command]
pub async fn stream_warm(state: State<'_, AppState>, track: Track) -> AppResult<()> {
    if matches!(track.source, TrackRef::Stream { .. }) {
        state.resolver.warm(&track).await?;
    }
    Ok(())
}

/// Más allá de esto, las filas tardarían más que las canciones.
const LISTS_LIMIT: Duration = Duration::from_secs(4);
const LISTS_EACH: usize = 10;

async fn some(search: impl Future<Output = AppResult<Vec<Collection>>>) -> Vec<Collection> {
    match tokio::time::timeout(LISTS_LIMIT, search).await {
        Ok(Ok(mut found)) => {
            found.truncate(LISTS_EACH);
            found
        }
        Ok(Err(error)) => {
            tracing::warn!(code = error.code(), "búsqueda sin una de sus filas");
            Vec::new()
        }
        Err(_) => Vec::new(),
    }
}

/// Uno de cada: así se ven las dos clases sin desplazar la fila.
fn alternate(first: Vec<Collection>, second: Vec<Collection>) -> Vec<Collection> {
    let mut second = second.into_iter();
    let mut mixed: Vec<Collection> = first
        .into_iter()
        .flat_map(|one| [Some(one), second.next()])
        .flatten()
        .collect();
    mixed.extend(second);
    mixed
}

/// Filas que van sobre las canciones: artistas y, después, playlists y álbumes.
#[tauri::command]
pub async fn search_collections(
    state: State<'_, AppState>,
    query: String,
) -> AppResult<Vec<Section>> {
    let client = &state.innertube;
    let (artists, playlists, albums) = tokio::join!(
        some(client.search_artists(&query)),
        some(client.search_playlists(&query)),
        some(client.search_albums(&query)),
    );
    let row = |key: &str, items: Vec<Collection>| Section {
        title_key: Some(key.to_owned()),
        items: items
            .into_iter()
            .map(|collection| Entry::Collection { collection })
            .collect(),
        ..Section::default()
    };
    let mut rows = vec![
        row("library.artists", artists),
        row("search.lists", alternate(playlists, albums)),
    ];
    rows.retain(|section| !section.items.is_empty());
    Ok(rows)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::model::CollectionKind;

    #[test]
    fn mixes_both_kinds_without_losing_any() {
        let list = |ids: &[&str]| -> Vec<Collection> {
            ids.iter()
                .map(|id| Collection {
                    id: (*id).to_owned(),
                    params: None,
                    kind: CollectionKind::Album,
                    title: String::new(),
                    subtitle: String::new(),
                    cover_url: None,
                })
                .collect()
        };
        let ids = |found: Vec<Collection>| found.into_iter().map(|c| c.id).collect::<Vec<_>>();
        assert_eq!(
            ids(alternate(list(&["a"]), list(&["1", "2"]))),
            ["a", "1", "2"]
        );
        assert_eq!(
            ids(alternate(list(&["a", "b"]), list(&["1"]))),
            ["a", "1", "b"]
        );
    }
}
