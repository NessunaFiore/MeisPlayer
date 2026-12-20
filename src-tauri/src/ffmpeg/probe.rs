//! Duración, etiquetas y códec de un archivo local.

use std::path::Path;
use std::time::Duration;

use serde_json::Value;

use crate::error::{AppError, AppResult};

#[derive(Debug, Default, PartialEq)]
pub struct Probe {
    pub title: Option<String>,
    pub artist: Option<String>,
    pub album: Option<String>,
    pub album_artist: Option<String>,
    pub track_no: u32,
    pub duration_ms: Option<u32>,
    pub codec: Option<String>,
}

pub async fn probe(path: &Path) -> AppResult<Probe> {
    let mut command = crate::process::command("ffprobe")?;
    command
        .args(["-v", "error", "-select_streams", "a:0", "-show_entries"])
        .arg("format=duration:format_tags:stream=codec_name:stream_tags")
        .args(["-of", "json"])
        .arg(path);
    let output = crate::process::run(command, Duration::from_secs(20)).await?;
    if !output.status.success() {
        return Err(AppError::Ffmpeg(
            "ffprobe no pudo leer el archivo".to_owned(),
        ));
    }
    Ok(parse(&serde_json::from_slice(&output.stdout)?))
}

fn parse(json: &Value) -> Probe {
    // Ogg y Opus guardan las etiquetas en el flujo; el resto en el contenedor.
    let tag = |name: &str| {
        [&json["format"]["tags"], &json["streams"][0]["tags"]]
            .iter()
            .filter_map(|tags| tags.as_object())
            .flatten()
            .find(|(key, _)| key.eq_ignore_ascii_case(name))
            .and_then(|(_, value)| value.as_str())
            .map(str::trim)
            .filter(|text| !text.is_empty())
            .map(str::to_owned)
    };
    Probe {
        title: tag("title"),
        artist: tag("artist"),
        album: tag("album"),
        album_artist: tag("album_artist").or_else(|| tag("albumartist")),
        // Puede venir como "3/12".
        track_no: tag("track")
            .and_then(|text| text.split('/').next()?.trim().parse().ok())
            .unwrap_or(0),
        duration_ms: json["format"]["duration"]
            .as_str()
            .and_then(|text| text.parse::<f64>().ok())
            .map(|seconds| (seconds * 1000.0) as u32),
        codec: json["streams"][0]["codec_name"].as_str().map(str::to_owned),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_tags_from_container_or_stream() {
        let json = serde_json::json!({
            "streams": [{ "codec_name": "opus", "tags": { "TITLE": "Uno" } }],
            "format": { "duration": "12.5", "tags": { "artist": "Ana" } }
        });
        let probe = parse(&json);
        assert_eq!(probe.title.as_deref(), Some("Uno"));
        assert_eq!(probe.artist.as_deref(), Some("Ana"));
        assert_eq!(probe.duration_ms, Some(12_500));
    }
}
