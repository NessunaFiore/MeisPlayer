//! Modo API oficial: canciones con álbum, año y portada, paginando.

use serde_json::Value;

use super::link::{Kind, Resource};
use super::SpotifyPlaylist;
use crate::error::{AppError, AppResult};
use crate::model::Song;

const BASE: &str = "https://api.spotify.com/v1";

async fn get(http: &reqwest::Client, token: &str, url: &str) -> AppResult<Value> {
    let response = http.get(url).bearer_auth(token).send().await?;
    match response.status().as_u16() {
        401 => Err(AppError::AuthRequired),
        // Dueño de la app sin Premium, o cuenta sin autorizar en ella.
        403 => Err(AppError::Forbidden),
        429 => Err(AppError::RateLimited),
        404 => Err(AppError::NotFound),
        _ => Ok(response.error_for_status()?.json().await?),
    }
}

/// Todas las páginas de una colección.
async fn pages(http: &reqwest::Client, token: &str, first: String) -> AppResult<Vec<Value>> {
    let mut items = Vec::new();
    let mut next = Some(first);
    while let Some(url) = next {
        let page = get(http, token, &url).await?;
        next = page["next"]
            .as_str()
            .filter(|u| u.starts_with(BASE))
            .map(str::to_owned);
        if let Some(found) = page["items"].as_array() {
            items.extend(found.iter().cloned());
        }
    }
    Ok(items)
}

fn song(track: &Value, album: &Value) -> Option<Song> {
    let text = |v: &Value| v.as_str().unwrap_or_default().to_owned();
    let title = track["name"].as_str()?.to_owned();
    Some(Song {
        title,
        artist: text(&track["artists"][0]["name"]),
        album: text(&album["name"]),
        year: text(&album["release_date"]).chars().take(4).collect(),
        duration_ms: u32::try_from(track["duration_ms"].as_u64().unwrap_or(0)).unwrap_or(0),
        cover_url: album["images"][0]["url"].as_str().map(str::to_owned),
        link: text(&track["external_urls"]["spotify"]),
        ..Song::default()
    })
}

pub async fn songs(
    http: &reqwest::Client,
    token: &str,
    resource: &Resource,
) -> AppResult<Vec<Song>> {
    let id = &resource.id;
    let songs: Vec<Song> = match resource.kind {
        Kind::Track => {
            let track = get(http, token, &format!("{BASE}/tracks/{id}")).await?;
            song(&track, &track["album"]).into_iter().collect()
        }
        Kind::Album => {
            let album = get(http, token, &format!("{BASE}/albums/{id}")).await?;
            let first = format!("{BASE}/albums/{id}/tracks?limit=50");
            let tracks = pages(http, token, first).await?;
            tracks.iter().filter_map(|t| song(t, &album)).collect()
        }
        Kind::Playlist => {
            let first = format!("{BASE}/playlists/{id}/items?limit=100");
            let items = pages(http, token, first).await?;
            items
                .iter()
                .filter_map(|item| {
                    let track = if item["track"].is_object() {
                        &item["track"]
                    } else {
                        &item["item"]
                    };
                    song(track, &track["album"])
                })
                .collect()
        }
    };
    if songs.is_empty() {
        return Err(AppError::SourceUnavailable);
    }
    Ok(songs)
}

fn playlist(item: &Value) -> Option<SpotifyPlaylist> {
    // Spotify renombró `tracks` a `items`; se aceptan los dos.
    let total = [&item["items"], &item["tracks"]]
        .iter()
        .find_map(|v| v["total"].as_u64())
        .unwrap_or(0);
    Some(SpotifyPlaylist {
        id: item["id"].as_str()?.to_owned(),
        name: item["name"].as_str()?.to_owned(),
        tracks: u32::try_from(total).unwrap_or(0),
        cover_url: item["images"][0]["url"].as_str().map(str::to_owned),
    })
}

pub async fn playlist_name(http: &reqwest::Client, token: &str, id: &str) -> AppResult<String> {
    let data = get(http, token, &format!("{BASE}/playlists/{id}?fields=name")).await?;
    data["name"]
        .as_str()
        .map(str::to_owned)
        .ok_or(AppError::NotFound)
}

/// Las listas de la cuenta: propias y seguidas.
pub async fn playlists(http: &reqwest::Client, token: &str) -> AppResult<Vec<SpotifyPlaylist>> {
    let items = pages(http, token, format!("{BASE}/me/playlists?limit=50")).await?;
    Ok(items.iter().filter_map(playlist).collect())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn lee_listas_con_el_campo_nuevo_o_el_antiguo() {
        let new = playlist(&json!({ "id": "a", "name": "Uno", "items": { "total": 3 } }));
        let old = playlist(&json!({ "id": "b", "name": "Dos", "tracks": { "total": 5 } }));
        assert_eq!(new.map(|p| p.tracks), Some(3));
        assert_eq!(old.map(|p| p.tracks), Some(5));
    }
}
