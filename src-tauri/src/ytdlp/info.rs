//! La parte que interesa del JSON de yt-dlp.

use std::collections::BTreeMap;

use serde::Deserialize;

#[derive(Debug, Deserialize)]
pub struct Info {
    pub url: String,
    pub ext: String,
    #[serde(default)]
    pub http_headers: BTreeMap<String, String>,
}

impl Info {
    pub fn mime(&self) -> &'static str {
        match self.ext.as_str() {
            "m4a" | "mp4" => "audio/mp4",
            "mp3" => "audio/mpeg",
            _ => "audio/webm",
        }
    }

    pub fn expires_at(&self) -> Option<u64> {
        expiry(&self.url)
    }
}

/// Las URL de YouTube declaran su caducidad en el parámetro `expire`.
pub fn expiry(url: &str) -> Option<u64> {
    let query = url.split_once('?')?.1;
    query
        .split('&')
        .find_map(|pair| pair.strip_prefix("expire=")?.parse().ok())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_expiry_and_mime() {
        let info: Info = serde_json::from_str(
            r#"{"url":"https://a.test/v?x=1&expire=1700000000&y=2","ext":"webm"}"#,
        )
        .expect("json");
        assert_eq!(info.expires_at(), Some(1_700_000_000));
        assert_eq!(info.mime(), "audio/webm");
    }
}
