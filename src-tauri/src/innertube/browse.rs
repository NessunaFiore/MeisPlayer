//! Inicio, exploración, colecciones y datos de la cuenta.

use serde_json::{json, Value};

use super::client::Client;
use super::parse::{cover, entries, first, page, text};
use crate::error::AppResult;
use crate::model::{Collection, CollectionKind, Entry, Page};

/// Límite de peticiones de continuación por página.
const HOME_PAGES: usize = 3;
const LIST_PAGES: usize = 10;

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

    /// Playlist, álbum, artista o categoría. Las listas largas se completan.
    pub async fn collection(&self, id: &str, params: Option<&str>) -> AppResult<Page> {
        let response = self.browse_raw(id, params).await?;
        let mut result = page(&response);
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

fn continuation(response: &Value) -> Option<String> {
    first(response, "continuationItemRenderer")?["continuationEndpoint"]["continuationCommand"]
        ["token"]
        .as_str()
        .map(str::to_owned)
}
