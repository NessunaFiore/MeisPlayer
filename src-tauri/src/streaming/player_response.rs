//! Lectura de la respuesta de `/player`: qué audio conviene y por qué falló si no lo hay.

use serde_json::Value;

use crate::error::{AppError, AppResult};

pub struct Answer {
    pub url: String,
    pub mime: String,
    pub size: u64,
}

pub fn parse(root: &Value) -> AppResult<Answer> {
    let playability = &root["playabilityStatus"];
    let reason = playability["reason"].as_str().unwrap_or_default();
    match playability["status"].as_str() {
        Some("OK") => {}
        // Verificación de robot: afecta a todo. Edad o privado: solo a este vídeo.
        Some("LOGIN_REQUIRED") if reason.contains("bot") => return Err(AppError::AuthRequired),
        _ => return Err(AppError::SourceUnavailable),
    }
    root["streamingData"]["adaptiveFormats"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(read)
        .max_by_key(|(rank, _)| *rank)
        .map(|(_, answer)| answer)
        .ok_or(AppError::SourceUnavailable)
}

/// (idioma original, sin compresión de volumen, webm, bitrate), de más a menos importante.
type Rank = (bool, bool, bool, u64);

/// Como con yt-dlp, se prefiere webm/opus porque busca con precisión.
fn read(format: &Value) -> Option<(Rank, Answer)> {
    let mime = format["mimeType"].as_str()?.split(';').next()?;
    if !mime.starts_with("audio/") {
        return None;
    }
    let size = format["contentLength"].as_str()?.parse().ok()?;
    if size == 0 {
        return None;
    }
    let rank = (
        format["audioTrack"]["audioIsDefault"]
            .as_bool()
            .unwrap_or(true),
        !format["isDrc"].as_bool().unwrap_or(false),
        mime == "audio/webm",
        format["bitrate"].as_u64().unwrap_or(0),
    );
    let answer = Answer {
        url: format["url"].as_str()?.to_owned(),
        mime: mime.to_owned(),
        size,
    };
    Some((rank, answer))
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn format(url: &str, mime: &str, bitrate: u64) -> Value {
        json!({ "url": url, "mimeType": mime, "bitrate": bitrate, "contentLength": "10" })
    }

    #[test]
    fn prefers_original_opus() {
        let mut dubbed = format("dub", "audio/webm; codecs=\"opus\"", 900);
        dubbed["audioTrack"] = json!({ "audioIsDefault": false });
        let mut flat = format("drc", "audio/webm", 800);
        flat["isDrc"] = json!(true);
        let root = json!({
            "playabilityStatus": { "status": "OK" },
            "streamingData": { "adaptiveFormats": [
                format("video", "video/mp4", 9000),
                format("aac", "audio/mp4", 500),
                dubbed,
                flat,
                format("low", "audio/webm", 50),
                format("good", "audio/webm", 130),
            ]}
        });
        let answer = parse(&root).expect("audio");
        assert_eq!(
            (answer.url.as_str(), answer.mime.as_str()),
            ("good", "audio/webm")
        );
    }

    #[test]
    fn tells_blocks_from_missing_videos() {
        let parsed =
            |s: &str, r: &str| parse(&json!({ "playabilityStatus": { "status": s, "reason": r } }));
        assert!(matches!(
            parsed("LOGIN_REQUIRED", "Sign in to confirm you’re not a bot"),
            Err(AppError::AuthRequired)
        ));
        for (status, reason) in [
            ("LOGIN_REQUIRED", "Sign in to confirm your age"),
            ("ERROR", "Video unavailable"),
        ] {
            assert!(matches!(
                parsed(status, reason),
                Err(AppError::SourceUnavailable)
            ));
        }
    }
}
