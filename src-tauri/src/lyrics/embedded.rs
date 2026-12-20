//! Letras guardadas dentro del archivo: SYLT/USLT en MP3; etiquetas en el resto.

use std::io::Read;
use std::path::Path;
use std::time::Duration;

use serde_json::Value;

use super::id3;
use crate::model::LyricLine;

/// Una etiqueta ID3 razonable, portada incluida.
const MAX_TAG: usize = 16 * 1024 * 1024;

pub enum Embedded {
    Timed(Vec<LyricLine>),
    Text(String),
}

fn id3_tag(path: &Path) -> Option<Vec<u8>> {
    let mut file = std::fs::File::open(path).ok()?;
    let mut header = [0u8; 10];
    file.read_exact(&mut header).ok()?;
    let size = id3::tag_size(&header)?;
    if size > MAX_TAG {
        return None;
    }
    let mut tag = header.to_vec();
    file.take(size as u64).read_to_end(&mut tag).ok()?;
    Some(tag)
}

async fn probed(path: &Path) -> Option<String> {
    let mut command = crate::process::command("ffprobe").ok()?;
    command
        .args(["-v", "error", "-show_entries", "format_tags:stream_tags"])
        .args(["-of", "json"])
        .arg(path);
    let output = crate::process::run(command, Duration::from_secs(20))
        .await
        .ok()?;
    find_text(&serde_json::from_slice(&output.stdout).ok()?)
}

/// Busca una etiqueta de letra en el formato o en las pistas.
fn find_text(data: &Value) -> Option<String> {
    let groups =
        std::iter::once(&data["format"]).chain(data["streams"].as_array().into_iter().flatten());
    groups
        .filter_map(|group| group["tags"].as_object())
        .flatten()
        .find(|(key, _)| {
            let key = key.to_ascii_lowercase();
            key.starts_with("lyrics") || key == "syncedlyrics" || key == "unsyncedlyrics"
        })
        .and_then(|(_, value)| value.as_str().map(str::to_owned))
}

pub async fn read(path: &Path) -> Option<Embedded> {
    if let Some(found) = id3_tag(path).and_then(|tag| id3::lyrics(&tag)) {
        return Some(found);
    }
    probed(path).await.map(Embedded::Text)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn finds_vorbis_and_mp4_tags() {
        let data =
            serde_json::json!({ "format": {}, "streams": [{ "tags": { "LYRICS": "hola" } }] });
        assert_eq!(find_text(&data).as_deref(), Some("hola"));
    }
}
