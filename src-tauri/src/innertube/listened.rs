//! Aviso de "canción escuchada" para el historial de la cuenta, como hace la web.

use std::time::{SystemTime, UNIX_EPOCH};

use reqwest::Url;
use serde_json::{json, Value};

use super::client::Client;
use crate::error::{AppError, AppResult};

const ALPHABET: &[u8; 64] = b"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_";

impl Client {
    /// Sin sesión no hay historial en el que anotar.
    pub async fn mark_listened(&self, video: &str) -> AppResult<()> {
        if !self.signed_in() {
            return Ok(());
        }
        let days = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |t| t.as_secs() / 86_400);
        let body = json!({
            "videoId": video,
            "playbackContext": { "contentPlaybackContext": { "signatureTimestamp": days.saturating_sub(1) } }
        });
        let response = self.post("player", body, true).await?;
        let url = notice(&response, &nonce()).ok_or(AppError::NotFound)?;
        self.visit(url).await
    }
}

/// Identificador de una reproducción: 16 caracteres al azar.
fn nonce() -> String {
    (0..16)
        .map(|_| char::from(ALPHABET[fastrand::usize(..ALPHABET.len())]))
        .collect()
}

/// Solo se avisa a YouTube: la petición lleva la sesión.
fn notice(response: &Value, nonce: &str) -> Option<Url> {
    let base = response["playbackTracking"]["videostatsPlaybackUrl"]["baseUrl"].as_str()?;
    let mut url = Url::parse(base).ok()?;
    let host = url.host_str()?;
    if url.scheme() != "https" || !(host == "youtube.com" || host.ends_with(".youtube.com")) {
        return None;
    }
    url.query_pairs_mut()
        .append_pair("ver", "2")
        .append_pair("c", "WEB_REMIX")
        .append_pair("cpn", nonce);
    Some(url)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn response(url: &str) -> Value {
        json!({ "playbackTracking": { "videostatsPlaybackUrl": { "baseUrl": url } } })
    }

    #[test]
    fn completes_the_address_from_the_player() {
        let from = response("https://s.youtube.com/api/stats/playback?docid=abc&ei=x");
        let url = notice(&from, "0123456789abcdef").expect("url");
        assert!(url
            .as_str()
            .ends_with("ei=x&ver=2&c=WEB_REMIX&cpn=0123456789abcdef"));
        assert_eq!(nonce().len(), 16);
    }

    #[test]
    fn never_sends_the_session_elsewhere() {
        for bad in [
            "https://example.com/a",
            "http://s.youtube.com/a",
            "https://noyoutube.com/a",
        ] {
            assert!(notice(&response(bad), "x").is_none());
        }
        assert!(notice(&json!({}), "x").is_none());
    }
}
