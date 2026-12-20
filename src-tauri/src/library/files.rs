//! Convierte rutas elegidas por el usuario en pistas reproducibles.

use std::path::Path;

use crate::model::{Track, TrackRef};

/// Lo que el motor no reproduce se convierte al vuelo (ver `streaming::proxy::local`).
const AUDIO: [&str; 26] = [
    "mp3", "flac", "wav", "ogg", "oga", "opus", "m4a", "m4b", "aac", "mp4", "webm", "mka", "wma",
    "aif", "aiff", "alac", "caf", "ape", "wv", "tta", "mpc", "mp2", "ac3", "amr", "dsf", "dff",
];

pub fn is_audio(path: &Path) -> bool {
    path.extension()
        .and_then(|e| e.to_str())
        .is_some_and(|e| AUDIO.contains(&e.to_ascii_lowercase().as_str()))
}

/// Lee etiquetas y duración antes de encolar; omite lo que no es audio legible.
pub async fn local_tracks(paths: Vec<String>) -> Vec<Track> {
    let mut tracks = Vec::new();
    for path in paths {
        let file = Path::new(&path);
        if !is_audio(file) {
            continue;
        }
        let probe = match crate::ffmpeg::probe(file).await {
            Ok(probe) => probe,
            Err(error) => {
                tracing::warn!(%error, "archivo de audio ilegible");
                continue;
            }
        };
        let stem = file.file_stem().map(|s| s.to_string_lossy().into_owned());
        tracks.push(Track {
            id: format!("local:{}", path.to_lowercase()),
            title: probe.title.or(stem).unwrap_or_default(),
            artists: probe.artist.into_iter().collect(),
            album: probe.album,
            duration_ms: probe.duration_ms,
            cover_url: None,
            cover_key: None,
            source: TrackRef::Local { path },
        });
    }
    tracks
}
