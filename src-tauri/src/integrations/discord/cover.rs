//! Discord solo muestra imágenes públicas: la del servicio, o la de iTunes.

use serde_json::Value;

use crate::model::Track;

pub async fn public(http: &reqwest::Client, track: &Track) -> Option<String> {
    if let Some(url) = track
        .cover_url
        .as_deref()
        .filter(|u| u.starts_with("https://"))
    {
        return Some(url.to_owned());
    }
    let artist = track.artists.first().map_or("", String::as_str);
    let term = format!("{artist} {}", track.title);
    let response = http
        .get("https://itunes.apple.com/search")
        .query(&[("term", term.trim()), ("media", "music"), ("limit", "1")])
        .send()
        .await
        .ok()?;
    let data: Value = response.json().await.ok()?;
    let small = data["results"][0]["artworkUrl100"].as_str()?;
    small
        .starts_with("https://")
        .then(|| small.replace("100x100bb", "512x512bb"))
}
