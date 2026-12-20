//! Encuentra la letra de una canción y guarda su sincronía.

mod decode;
mod embedded;
mod id3;
pub mod lrc;
pub mod online;
mod store;

use std::path::{Path, PathBuf};

pub use store::Store;

use crate::error::{AppError, AppResult};
use crate::model::{LyricLine, LyricsDoc, LyricsSource, Track, TrackRef};

fn document(
    mut lines: Vec<LyricLine>,
    plain: Vec<String>,
    offset_ms: i32,
    source: LyricsSource,
) -> Option<LyricsDoc> {
    let synced = !lines.is_empty();
    if !synced {
        lines = plain
            .into_iter()
            .map(|text| LyricLine { at_ms: None, text })
            .collect();
    }
    (!lines.is_empty()).then_some(LyricsDoc {
        lines,
        synced,
        source,
        offset_ms,
    })
}

fn from_text(text: &str, source: LyricsSource) -> Option<LyricsDoc> {
    let parsed = lrc::parse(text);
    document(parsed.lines, parsed.plain, parsed.offset_ms, source)
}

fn from_file(path: &Path, source: LyricsSource) -> Option<LyricsDoc> {
    let bytes = std::fs::read(path).ok()?;
    from_text(&decode::decode(&bytes), source)
}

fn local_audio(track: &Track) -> Option<&Path> {
    match &track.source {
        TrackRef::Local { path } => Some(Path::new(path)),
        TrackRef::Stream { .. } => None,
    }
}

/// Orden: cargada a mano, `.lrc` junto al audio, incrustada, ya traída, `.txt`.
pub async fn discover(store: &Store, track: &Track) -> Option<LyricsDoc> {
    if let Some(found) = from_file(&store.manual(track), LyricsSource::Manual) {
        return Some(found);
    }
    if let Some(audio) = local_audio(track) {
        if let Some(found) = from_file(&audio.with_extension("lrc"), LyricsSource::Sidecar) {
            return Some(found);
        }
        let inside = match embedded::read(audio).await {
            Some(embedded::Embedded::Timed(lines)) => {
                document(lines, Vec::new(), 0, LyricsSource::Embedded)
            }
            Some(embedded::Embedded::Text(text)) => from_text(&text, LyricsSource::Embedded),
            None => None,
        };
        if inside.is_some() {
            return inside;
        }
    }
    if let Some(found) = from_file(&store.online(track), LyricsSource::Online) {
        return Some(found);
    }
    from_file(
        &local_audio(track)?.with_extension("txt"),
        LyricsSource::Text,
    )
}

pub async fn search(store: &Store, http: &reqwest::Client, track: &Track) -> Option<LyricsDoc> {
    let artist = track.artists.first().map_or("", String::as_str);
    let found = online::find(http, artist, &track.title, track.duration_ms.unwrap_or(0)).await?;
    let text = if found.timed.is_empty() {
        found.plain
    } else {
        lrc::to_lrc(&found.timed)
    };
    if let Err(error) = store.write(&store.online(track), &text) {
        tracing::warn!(%error, "no se pudo guardar la letra");
    }
    from_text(&text, LyricsSource::Online)
}

/// Copia un archivo elegido por el usuario como letra de esta canción.
pub fn import(store: &Store, track: &Track, file: &Path) -> AppResult<LyricsDoc> {
    import_bytes(store, track, &std::fs::read(file)?)
}

pub fn import_bytes(store: &Store, track: &Track, data: &[u8]) -> AppResult<LyricsDoc> {
    if data.len() > 1_000_000 {
        return Err(AppError::InvalidInput("el archivo es demasiado grande"));
    }
    let text = decode::decode(data);
    let found = from_text(&text, LyricsSource::Manual)
        .ok_or(AppError::InvalidInput("el archivo no tiene letra"))?;
    store.write(&store.manual(track), &text)?;
    Ok(found)
}

/// Archivo del que salió la letra, si es uno que se puede reescribir.
fn file_of(store: &Store, track: &Track, source: LyricsSource) -> Option<PathBuf> {
    match source {
        LyricsSource::Sidecar => local_audio(track).map(|a| a.with_extension("lrc")),
        LyricsSource::Manual => Some(store.manual(track)),
        LyricsSource::Online => Some(store.online(track)),
        LyricsSource::Embedded | LyricsSource::Text => None,
    }
}

/// Guarda la sincronía. El `.lrc` del usuario se copia antes a `.bak`.
pub fn save_offset(store: &Store, track: &Track, doc: &LyricsDoc) -> AppResult<()> {
    let Some(path) = file_of(store, track, doc.source) else {
        // Lo incrustado no se toca: se guarda una copia propia.
        let text = lrc::with_offset(&lrc::to_lrc(&doc.lines), doc.offset_ms);
        return Ok(store.write(&store.manual(track), &text)?);
    };
    if doc.source == LyricsSource::Sidecar {
        let mut backup = path.clone().into_os_string();
        backup.push(".bak");
        if !Path::new(&backup).exists() {
            std::fs::copy(&path, backup)?;
        }
    }
    let text = decode::decode(&std::fs::read(&path)?);
    std::fs::write(path, lrc::with_offset(&text, doc.offset_ms))?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn finds_the_sidecar_and_saves_offset_with_backup() {
        let dir = std::env::temp_dir().join(format!("meis-lyrics-{}", std::process::id()));
        std::fs::create_dir_all(&dir).expect("dir");
        let audio = dir.join("uno.mp3");
        std::fs::write(&audio, b"x").expect("audio");
        std::fs::write(audio.with_extension("lrc"), "[00:01.00]hola\n").expect("lrc");
        let store = Store::new(dir.join("own"));
        let track = Track {
            id: "local:uno".to_owned(),
            source: TrackRef::Local {
                path: audio.to_string_lossy().into_owned(),
            },
            title: "Uno".to_owned(),
            artists: Vec::new(),
            album: None,
            duration_ms: None,
            cover_url: None,
            cover_key: None,
        };
        let mut doc = discover(&store, &track).await.expect("doc");
        assert_eq!((doc.synced, doc.source), (true, LyricsSource::Sidecar));
        doc.offset_ms = 300;
        save_offset(&store, &track, &doc).expect("save");
        assert_eq!(
            discover(&store, &track).await.expect("again").offset_ms,
            300
        );
        assert!(dir.join("uno.lrc.bak").exists());
        std::fs::remove_dir_all(dir).expect("clean");
    }
}
