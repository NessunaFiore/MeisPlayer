//! Historial de descargas de v5 (`download_history.json`), solo lectura.

use std::path::Path;

use rusqlite::{Connection, OptionalExtension};
use serde::Deserialize;

use crate::downloader::history::{add, New};
use crate::error::AppResult;
use crate::model::{AudioFormat, Origin, Song};

const MARK: &str = "legacy_downloads";

#[derive(Deserialize, Default)]
#[serde(default)]
struct Old {
    title: String,
    artist: String,
    downloaded_at: String,
    audio_format: String,
    status: String,
    source_url: String,
    file_path: String,
    cover_url: String,
    error_reason: String,
}

pub fn import(connection: &mut Connection, file: &Path) -> AppResult<()> {
    let seen: Option<String> = connection
        .query_row("SELECT value FROM settings WHERE key = ?1", [MARK], |r| {
            r.get(0)
        })
        .optional()?;
    if seen.is_some() {
        return Ok(());
    }
    let Ok(bytes) = std::fs::read(file) else {
        return Ok(());
    };
    let entries: Vec<Old> = serde_json::from_slice(&bytes).unwrap_or_default();
    for old in entries.iter().filter(|o| !o.title.is_empty()) {
        let origin = if old.source_url.contains("spotify") {
            Origin::Spotify
        } else {
            Origin::Youtube
        };
        let song = Song {
            title: old.title.clone(),
            artist: old.artist.clone(),
            cover_url: (!old.cover_url.is_empty()).then(|| old.cover_url.clone()),
            link: old.source_url.clone(),
            origin,
            ..Song::default()
        };
        let entry = New {
            song: &song,
            format: if old.audio_format == "m4a" {
                AudioFormat::M4a
            } else {
                AudioFormat::Mp3
            },
            path: &old.file_path,
            failed: old.status == "failed",
            reason: &old.error_reason,
            date: &old.downloaded_at,
        };
        add(connection, &entry)?;
    }
    connection.execute(
        "INSERT OR REPLACE INTO settings(key, value) VALUES(?1, 'true')",
        [MARK],
    )?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn imports_once() {
        let mut connection = Connection::open_in_memory().expect("memoria");
        crate::db::migrate(&mut connection).expect("migración");
        let file = std::env::temp_dir().join(format!("meis-dl-{}.json", std::process::id()));
        let json = r#"[{"title":"Uno","artist":"Ana","audio_format":"m4a","status":"completed","downloaded_at":"2025-01-02T03:04:05"}]"#;
        std::fs::write(&file, json).expect("write");
        import(&mut connection, &file).expect("import");
        import(&mut connection, &file).expect("again");
        let records = crate::downloader::history::list(&mut connection).expect("list");
        assert_eq!(records.len(), 1);
        assert_eq!(records[0].date, "2025-01-02T03:04:05");
        std::fs::remove_file(file).expect("clean");
    }
}
