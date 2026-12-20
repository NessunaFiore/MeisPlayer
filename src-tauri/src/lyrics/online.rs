//! LRCLIB, un servicio abierto y sin claves.

use serde::Deserialize;

use super::lrc;
use crate::model::LyricLine;

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Hit {
    duration: Option<f64>,
    synced_lyrics: Option<String>,
    plain_lyrics: Option<String>,
}

#[derive(Debug, Default)]
pub struct Found {
    pub timed: Vec<LyricLine>,
    pub plain: String,
}

pub async fn find(
    http: &reqwest::Client,
    artist: &str,
    title: &str,
    duration_ms: u32,
) -> Option<Found> {
    let response = http
        .get("https://lrclib.net/api/search")
        .header("User-Agent", "MeisPlayer")
        .query(&[("artist_name", artist), ("track_name", title)])
        .send()
        .await
        .ok()?;
    let hits: Vec<Hit> = response.json().await.ok()?;
    let gap = |h: &Hit| {
        let seconds = f64::from(duration_ms) / 1000.0;
        h.duration.map_or(f64::MAX, |d| (d - seconds).abs())
    };
    let timed = hits
        .iter()
        .filter(|h| h.synced_lyrics.is_some() && (duration_ms == 0 || gap(h) <= 6.0))
        .min_by(|a, b| gap(a).total_cmp(&gap(b)))
        .and_then(|h| h.synced_lyrics.as_deref())
        .map(|text| lrc::parse(text).lines)
        .unwrap_or_default();
    let plain = if timed.is_empty() {
        hits.into_iter().find_map(|h| h.plain_lyrics)?
    } else {
        let texts: Vec<&str> = timed
            .iter()
            .map(|l| l.text.as_str())
            .filter(|t| !t.is_empty())
            .collect();
        texts.join("\n")
    };
    (!plain.trim().is_empty()).then_some(Found { timed, plain })
}
