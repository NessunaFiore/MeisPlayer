//! Historial de descargas, incluidos los fallos (alimenta los reportes).

use std::path::Path;

use rusqlite::{params, Connection};

use crate::error::AppResult;
use crate::model::{AudioFormat, DownloadRecord, Song};

pub struct New<'a> {
    pub song: &'a Song,
    pub format: AudioFormat,
    pub path: &'a str,
    pub failed: bool,
    pub reason: &'a str,
    /// Vacío: ahora.
    pub date: &'a str,
}

pub fn add(connection: &mut Connection, entry: &New) -> AppResult<()> {
    connection.execute(
        "INSERT INTO downloads(song, format, path, failed, reason, date) VALUES(?1, ?2, ?3, ?4, ?5,
         COALESCE(NULLIF(?6, ''), strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime')))",
        params![
            serde_json::to_string(entry.song)?,
            entry.format.extension(),
            entry.path,
            entry.failed,
            entry.reason,
            entry.date
        ],
    )?;
    Ok(())
}

pub fn list(connection: &mut Connection) -> AppResult<Vec<DownloadRecord>> {
    let mut statement = connection.prepare(
        "SELECT id, song, format, path, failed, reason, date FROM downloads ORDER BY date DESC, id DESC",
    )?;
    let rows = statement.query_map([], |row| {
        let song: String = row.get(1)?;
        let format: String = row.get(2)?;
        let path: String = row.get(3)?;
        let failed: bool = row.get(4)?;
        Ok(DownloadRecord {
            id: row.get(0)?,
            song: serde_json::from_str(&song).unwrap_or_default(),
            format: if format == "m4a" {
                AudioFormat::M4a
            } else {
                AudioFormat::Mp3
            },
            missing: !failed && !path.is_empty() && !Path::new(&path).is_file(),
            path,
            failed,
            reason: row.get(5)?,
            date: row.get(6)?,
        })
    })?;
    Ok(rows.collect::<Result<_, _>>()?)
}

pub fn song(connection: &mut Connection, id: i64) -> AppResult<Song> {
    let sql = "SELECT song FROM downloads WHERE id = ?1";
    let text: String = connection.query_row(sql, [id], |r| r.get(0))?;
    Ok(serde_json::from_str(&text)?)
}

/// Quita el registro (o todos); nunca el archivo.
pub fn remove(connection: &mut Connection, id: Option<i64>) -> AppResult<()> {
    connection.execute("DELETE FROM downloads WHERE ?1 IS NULL OR id = ?1", [id])?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn records_and_removes() {
        let mut connection = Connection::open_in_memory().expect("memoria");
        crate::db::migrate(&mut connection).expect("migración");
        let song = Song {
            title: "Uno".to_owned(),
            ..Song::default()
        };
        let entry = New {
            song: &song,
            format: AudioFormat::M4a,
            path: "Z:/no/existe.m4a",
            failed: false,
            reason: "",
            date: "",
        };
        add(&mut connection, &entry).expect("add");
        let records = list(&mut connection).expect("list");
        assert!(records[0].missing);
        assert_eq!(records[0].song.title, "Uno");
        remove(&mut connection, Some(records[0].id)).expect("remove");
        assert!(list(&mut connection).expect("list").is_empty());
    }
}
