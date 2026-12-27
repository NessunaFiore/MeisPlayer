//! Búsqueda de canciones, artistas, álbumes y listas en YouTube Music.

use serde_json::{json, Value};

use super::client::Client;
use super::parse::entries;
use crate::error::AppResult;
use crate::model::{Collection, CollectionKind, Entry, Track};

/// Filtro "Canciones" de la búsqueda.
const SONGS_FILTER: &str = "EgWKAQIIAWoMEA4QChADEAQQCRAF";
/// Filtro "Artistas".
const ARTISTS_FILTER: &str = "EgWKAQIgAWoMEA4QChADEAQQCRAF";
const ALBUMS_FILTER: &str = "EgWKAQIYAWoKEAkQChAFEAMQBA==";
const PLAYLISTS_FILTER: &str = "EgeKAQQoAEABagoQCRAKEAUQAxAE";

impl Client {
    pub async fn search_songs(&self, query: &str) -> AppResult<Vec<Track>> {
        let body = json!({ "query": query, "params": SONGS_FILTER });
        Ok(songs(&self.post("search", body, false).await?))
    }
}

impl Client {
    pub async fn search_artists(&self, query: &str) -> AppResult<Vec<Collection>> {
        self.search_kind(query, ARTISTS_FILTER, CollectionKind::Artist)
            .await
    }

    pub async fn search_albums(&self, query: &str) -> AppResult<Vec<Collection>> {
        self.search_kind(query, ALBUMS_FILTER, CollectionKind::Album)
            .await
    }

    pub async fn search_playlists(&self, query: &str) -> AppResult<Vec<Collection>> {
        self.search_kind(query, PLAYLISTS_FILTER, CollectionKind::Playlist)
            .await
    }

    async fn search_kind(
        &self,
        query: &str,
        filter: &str,
        kind: CollectionKind,
    ) -> AppResult<Vec<Collection>> {
        let body = json!({ "query": query, "params": filter });
        let response = self.post("search", body, false).await?;
        Ok(entries(&response)
            .into_iter()
            .filter_map(|entry| match entry {
                Entry::Collection { collection } if collection.kind == kind => Some(collection),
                _ => None,
            })
            .collect())
    }
}

fn songs(response: &Value) -> Vec<Track> {
    entries(response)
        .into_iter()
        .filter_map(|entry| match entry {
            Entry::Track { track } => Some(track),
            Entry::Collection { .. } => None,
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn run(text: &str, page: &str) -> Value {
        json!({ "text": text, "navigationEndpoint": { "browseEndpoint": {
            "browseEndpointContextSupportedConfigs": {
                "browseEndpointContextMusicConfig": { "pageType": page } } } } })
    }

    #[test]
    fn extracts_song_fields() {
        let column = |runs: Value| json!({ "musicResponsiveListItemFlexColumnRenderer": { "text": { "runs": runs } } });
        let response = json!({ "contents": [{ "musicResponsiveListItemRenderer": {
            "playlistItemData": { "videoId": "abc" },
            "flexColumns": [
                column(json!([{ "text": "Canción" }])),
                column(json!([
                    run("Ana", "MUSIC_PAGE_TYPE_ARTIST"), { "text": " • " },
                    run("Disco", "MUSIC_PAGE_TYPE_ALBUM"), { "text": " • " }, { "text": "3:05" }
                ]))
            ]
        } }] });
        let tracks = songs(&response);
        assert_eq!(tracks.len(), 1);
        assert_eq!(tracks[0].artists, ["Ana"]);
        assert_eq!(tracks[0].album.as_deref(), Some("Disco"));
        assert_eq!(tracks[0].duration_ms, Some(185_000));
    }
}
