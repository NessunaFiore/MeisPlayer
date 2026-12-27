//! Modo sin claves: la página incrustable de Spotify trae los datos en JSON.

use serde_json::Value;

use super::link::{Kind, Resource};
use crate::error::{AppError, AppResult};
use crate::model::Song;

const AGENT: &str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36";
/// La página pública no muestra más canciones de una lista.
const PLAYLIST_LIMIT: usize = 100;

async fn get(http: &reqwest::Client, url: &str) -> AppResult<String> {
    let response = http
        .get(url)
        .header("User-Agent", AGENT)
        .header("Accept-Language", "es,en;q=0.8")
        .send()
        .await?;
    Ok(response.error_for_status()?.text().await?)
}

async fn oembed(http: &reqwest::Client, resource_url: &str) -> Option<Value> {
    let response = http
        .get("https://open.spotify.com/oembed")
        .query(&[("url", resource_url)])
        .send()
        .await
        .ok()?;
    response.json().await.ok()
}

/// Miniatura oficial de un recurso.
pub async fn cover(http: &reqwest::Client, resource_url: &str) -> Option<String> {
    let data = oembed(http, resource_url).await?;
    data["thumbnail_url"].as_str().map(str::to_owned)
}

pub async fn name(http: &reqwest::Client, resource_url: &str) -> Option<String> {
    let data = oembed(http, resource_url).await?;
    data["title"].as_str().map(str::to_owned)
}

pub async fn songs(http: &reqwest::Client, resource: &Resource) -> AppResult<Vec<Song>> {
    let url = format!(
        "https://open.spotify.com/embed/{}/{}",
        resource.kind.path(),
        resource.id
    );
    parse(&get(http, &url).await?, resource)
}

fn entity(page: &str) -> Option<Value> {
    let start = page.find("id=\"__NEXT_DATA__\"")?;
    let json = &page[start + page[start..].find('>')? + 1..];
    let data: Value = serde_json::from_str(&json[..json.find("</script>")?]).ok()?;
    Some(data["props"]["pageProps"]["state"]["data"]["entity"].clone())
}

fn text(value: &Value) -> String {
    value
        .as_str()
        .unwrap_or_default()
        .replace('\u{a0}', " ")
        .trim()
        .to_owned()
}

/// La imagen más grande de las que ofrece la entidad.
fn image(entity: &Value) -> Option<String> {
    let lists = [
        &entity["visualIdentity"]["image"],
        &entity["coverArt"]["sources"],
    ];
    lists
        .into_iter()
        .filter_map(Value::as_array)
        .flatten()
        .max_by_key(|i| i["maxWidth"].as_u64().or(i["width"].as_u64()).unwrap_or(0))
        .and_then(|i| i["url"].as_str().map(str::to_owned))
}

fn parse(page: &str, resource: &Resource) -> AppResult<Vec<Song>> {
    let entity = entity(page).ok_or(AppError::SourceUnavailable)?;
    let duration = |v: &Value| u32::try_from(v["duration"].as_u64().unwrap_or(0)).unwrap_or(0);
    let song = |title: String, artist: String, duration_ms: u32, link: String| Song {
        title,
        artist,
        duration_ms,
        link,
        ..Song::default()
    };
    let songs: Vec<Song> = if resource.kind == Kind::Track {
        let artist = entity["artists"]
            .as_array()
            .into_iter()
            .flatten()
            .map(|a| text(&a["name"]))
            .find(|n| !n.is_empty())
            .unwrap_or_default();
        let mut one = song(
            text(&entity["name"]),
            artist,
            duration(&entity),
            resource.url(),
        );
        one.cover_url = image(&entity);
        one.year = text(&entity["releaseDate"]["isoString"])
            .chars()
            .take(4)
            .collect();
        vec![one]
    } else {
        let album = resource.kind == Kind::Album;
        let shared = album.then(|| image(&entity)).flatten();
        let name = text(&entity["name"]);
        let limit = if album { usize::MAX } else { PLAYLIST_LIMIT };
        entity["trackList"]
            .as_array()
            .into_iter()
            .flatten()
            .take(limit)
            .map(|row| {
                let link = row["uri"]
                    .as_str()
                    .and_then(super::link::parse)
                    .map_or_else(|| resource.url(), |r| r.url());
                // "A, B": como en v5, se etiqueta con el primer artista.
                let artist = text(&row["subtitle"])
                    .split(", ")
                    .next()
                    .unwrap_or_default()
                    .to_owned();
                let mut one = song(text(&row["title"]), artist, duration(row), link);
                one.cover_url.clone_from(&shared);
                if album {
                    one.album.clone_from(&name);
                }
                one
            })
            .collect()
    };
    let songs: Vec<Song> = songs.into_iter().filter(|s| !s.title.is_empty()).collect();
    if songs.is_empty() {
        return Err(AppError::SourceUnavailable);
    }
    Ok(songs)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn page(entity: &str) -> String {
        format!(
            r#"<script id="__NEXT_DATA__" type="application/json">{{"props":{{"pageProps":{{"state":{{"data":{{"entity":{entity}}}}}}}}}}}</script>"#
        )
    }

    #[test]
    fn reads_rows_of_an_album_with_the_shared_cover() {
        let html = page(
            r#"{"name":"Disco","visualIdentity":{"image":[{"url":"s","maxWidth":64},{"url":"g","maxWidth":300}]},
               "trackList":[{"uri":"spotify:track:aa","title":"Uno","subtitle":"Ana,\u00a0Beto","duration":1000},{"title":""}]}"#,
        );
        let resource = Resource {
            kind: Kind::Album,
            id: "x".to_owned(),
        };
        let songs = parse(&html, &resource).expect("songs");
        assert_eq!(songs.len(), 1);
        assert_eq!(songs[0].artist, "Ana");
        assert_eq!(songs[0].album, "Disco");
        assert_eq!(songs[0].cover_url.as_deref(), Some("g"));
        assert_eq!(songs[0].link, "https://open.spotify.com/track/aa");
    }

    #[test]
    fn an_empty_page_is_an_error() {
        let resource = Resource {
            kind: Kind::Playlist,
            id: "x".to_owned(),
        };
        assert!(parse("<html></html>", &resource).is_err());
    }
}
