//! Inicio, exploración, colecciones y datos de la cuenta.

use serde_json::{json, Value};

use super::client::Client;
use super::parse::{cover, entries, first, page, text};
use crate::error::AppResult;
use crate::model::{Collection, CollectionKind, Entry, Page, PageChunk};

/// Límite de peticiones de continuación por página.
const HOME_PAGES: usize = 3;
const LIST_PAGES: usize = 10;
/// Canciones más escuchadas en la página de un artista.
const ARTIST_SONGS: usize = 10;

impl Client {
    async fn browse_raw(&self, id: &str, params: Option<&str>) -> AppResult<Value> {
        let mut body = json!({ "browseId": id });
        if let Some(params) = params {
            body["params"] = json!(params);
        }
        self.post("browse", body, true).await
    }

    /// Inicio en el orden exacto que entrega YouTube Music.
    pub async fn home(&self) -> AppResult<Page> {
        let mut response = self.browse_raw("FEmusic_home", None).await?;
        let mut home = page(&response);
        for _ in 0..HOME_PAGES {
            let Some(token) = first(&response, "nextContinuationData")
                .and_then(|data| data["continuation"].as_str())
                .map(str::to_owned)
            else {
                break;
            };
            let endpoint = format!("browse?ctoken={token}&continuation={token}&type=next");
            response = self.post(&endpoint, json!({}), true).await?;
            home.sections.extend(page(&response).sections);
        }
        Ok(home)
    }

    /// Novedades, tendencias y estados de ánimo.
    pub async fn explore(&self) -> AppResult<Page> {
        let mut explore = page(&self.browse_raw("FEmusic_explore", None).await?);
        let moods = page(&self.browse_raw("FEmusic_moods_and_genres", None).await?);
        // La portada de exploración repite los estados de ánimo en una sola tira.
        explore
            .sections
            .retain(|section| section.title.is_empty() || !section.items.iter().all(is_mood));
        explore.sections.extend(moods.sections);
        Ok(explore)
    }

    /// Primer bloque inmediato de una playlist, álbum, artista o categoría (con token para seguir cargando).
    pub async fn collection_first(&self, id: &str, params: Option<&str>) -> AppResult<Page> {
        let response = self.browse_raw(id, params).await?;
        let mut result = page(&response);
        if let Some(list) = artist_songs(&response) {
            self.more_songs(&mut result, &list).await;
            return Ok(result);
        }
        result.continuation = continuation(&response);
        Ok(result)
    }

    /// Siguiente bloque de pistas para una playlist larga.
    pub async fn continuation_chunk(&self, token: &str) -> AppResult<PageChunk> {
        let more = self
            .post("browse", json!({ "continuation": token }), true)
            .await?;
        Ok(PageChunk {
            items: entries(&more),
            continuation: continuation(&more),
        })
    }

    /// Playlist, álbum, artista o categoría. Las listas largas se completan.
    pub async fn collection(&self, id: &str, params: Option<&str>) -> AppResult<Page> {
        let response = self.browse_raw(id, params).await?;
        let mut result = page(&response);
        if let Some(list) = artist_songs(&response) {
            self.more_songs(&mut result, &list).await;
            return Ok(result);
        }
        let mut token = continuation(&response);
        for _ in 0..LIST_PAGES {
            let (Some(current), Some(section)) = (token, result.sections.first_mut()) else {
                break;
            };
            let more = self
                .post("browse", json!({ "continuation": current }), true)
                .await?;
            section.items.extend(entries(&more));
            token = continuation(&more);
        }
        Ok(result)
    }

    /// La página de un artista solo trae cinco canciones; el resto está en su lista larga.
    async fn more_songs(&self, artist: &mut Page, list: &str) {
        match self.browse_raw(list, None).await {
            Ok(response) => {
                let mut songs = entries(&response);
                songs.retain(|entry| matches!(entry, Entry::Track { .. }));
                songs.truncate(ARTIST_SONGS);
                let top = artist
                    .sections
                    .iter_mut()
                    .find(|section| matches!(section.items.first(), Some(Entry::Track { .. })));
                if let Some(top) = top.filter(|top| top.items.len() < songs.len()) {
                    top.items = songs;
                }
            }
            Err(error) => tracing::warn!(code = error.code(), "artista con solo cinco canciones"),
        }
    }

    pub async fn library_playlists(&self) -> AppResult<Vec<Collection>> {
        let response = self.browse_raw("FEmusic_liked_playlists", None).await?;
        Ok(entries(&response)
            .into_iter()
            .filter_map(|entry| match entry {
                Entry::Collection { collection } => Some(collection),
                Entry::Track { .. } => None,
            })
            .filter(|c| c.kind == CollectionKind::Playlist)
            .collect())
    }

    /// Nombre y foto del canal con el que se está usando la cuenta.
    pub async fn account(&self) -> AppResult<Option<(String, Option<String>)>> {
        let response = self.post("account/account_menu", json!({}), true).await?;
        Ok(first(&response, "activeAccountHeaderRenderer")
            .map(|header| (text(&header["accountName"]), cover(&header["accountPhoto"])))
            .filter(|(name, _)| !name.is_empty()))
    }
}

fn is_mood(entry: &Entry) -> bool {
    matches!(entry, Entry::Collection { collection } if collection.kind == CollectionKind::Mood)
}

/// Lista con todas las canciones, solo en la página de un artista.
fn artist_songs(response: &Value) -> Option<String> {
    first(response, "musicShelfRenderer")?["bottomEndpoint"]["browseEndpoint"]["browseId"]
        .as_str()
        .filter(|id| id.starts_with("VL"))
        .map(str::to_owned)
}

fn continuation(response: &Value) -> Option<String> {
    first(response, "continuationItemRenderer")?["continuationEndpoint"]["continuationCommand"]
        ["token"]
        .as_str()
        .map(str::to_owned)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_an_artist_page_has_a_longer_song_list() {
        let shelf = |bottom: Value| json!({ "a": { "musicShelfRenderer": bottom } });
        let artist =
            shelf(json!({ "bottomEndpoint": { "browseEndpoint": { "browseId": "VLOLAK1" } } }));
        assert_eq!(artist_songs(&artist).as_deref(), Some("VLOLAK1"));
        assert_eq!(artist_songs(&shelf(json!({ "contents": [] }))), None);
    }
}
