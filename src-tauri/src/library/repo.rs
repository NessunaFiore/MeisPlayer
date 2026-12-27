//! Carpetas y pistas indexadas en SQLite.

use std::collections::{HashMap, HashSet};
use std::path::Path;

use rusqlite::{params, Connection, Row};

use super::covers;
use crate::error::AppResult;
use crate::model::{Track, TrackRef};

/// Una fila de la biblioteca tal como se guarda.
#[derive(Debug, Clone, Default)]
pub struct Entry {
    pub path: String,
    pub folder: String,
    pub title: String,
    pub artist: String,
    pub album: String,
    pub album_artist: String,
    pub track_no: u32,
    pub duration_ms: u32,
    pub mtime: i64,
    pub cover_key: String,
}

const COLUMNS: &str =
    "path, folder, title, artist, album, album_artist, track_no, duration_ms, mtime, cover_key";

fn entry(row: &Row) -> rusqlite::Result<Entry> {
    Ok(Entry {
        path: row.get(0)?,
        folder: row.get(1)?,
        title: row.get(2)?,
        artist: row.get(3)?,
        album: row.get(4)?,
        album_artist: row.get(5)?,
        track_no: row.get(6)?,
        duration_ms: row.get(7)?,
        mtime: row.get(8)?,
        cover_key: row.get(9)?,
    })
}

pub fn local_id(path: &str) -> String {
    format!("local:{}", path.to_lowercase())
}

impl Entry {
    pub fn track(&self, covers_dir: &Path) -> Track {
        let some = |text: &String| Some(text.clone()).filter(|t| !t.is_empty());
        Track {
            id: local_id(&self.path),
            source: TrackRef::Local {
                path: self.path.clone(),
            },
            title: self.title.clone(),
            artists: some(&self.artist).into_iter().collect(),
            album: some(&self.album),
            duration_ms: Some(self.duration_ms).filter(|d| *d > 0),
            cover_url: covers::url(covers_dir, &self.cover_key),
            cover_key: some(&self.cover_key),
        }
    }
}

pub fn upsert(connection: &mut Connection, entries: &[Entry]) -> AppResult<()> {
    let transaction = connection.transaction()?;
    {
        let mut statement = transaction.prepare(&format!(
            "INSERT OR REPLACE INTO tracks({COLUMNS}) VALUES(?1,?2,?3,?4,?5,?6,?7,?8,?9,?10)"
        ))?;
        for e in entries {
            statement.execute(params![
                e.path,
                e.folder,
                e.title,
                e.artist,
                e.album,
                e.album_artist,
                e.track_no,
                e.duration_ms,
                e.mtime,
                e.cover_key
            ])?;
        }
    }
    transaction.commit()?;
    Ok(())
}

/// Ordenadas por artista, álbum y número de pista.
pub fn all(connection: &mut Connection) -> AppResult<Vec<Entry>> {
    let mut statement = connection.prepare(&format!(
        "SELECT {COLUMNS} FROM tracks
         ORDER BY artist COLLATE NOCASE, album COLLATE NOCASE, track_no, title COLLATE NOCASE"
    ))?;
    let rows = statement.query_map([], entry)?;
    Ok(rows.collect::<Result<_, _>>()?)
}

/// Saca una canción de la biblioteca sin borrar el archivo.
pub fn exclude(connection: &mut Connection, path: &str) -> AppResult<()> {
    connection.execute(
        "INSERT OR REPLACE INTO excluded SELECT path, folder FROM tracks WHERE path = ?1",
        [path],
    )?;
    connection.execute("DELETE FROM tracks WHERE path = ?1", [path])?;
    Ok(())
}

/// Deshace `exclude`.
pub fn restore(connection: &mut Connection, path: &str) -> AppResult<()> {
    connection.execute("DELETE FROM excluded WHERE path = ?1", [path])?;
    Ok(())
}

pub fn excluded(connection: &mut Connection) -> AppResult<HashSet<String>> {
    let mut statement = connection.prepare("SELECT path FROM excluded")?;
    let rows = statement.query_map([], |r| r.get(0))?;
    Ok(rows.collect::<Result<_, _>>()?)
}

/// Carpeta dueña y fecha de cada archivo indexado. Se miran todas las carpetas:
/// con una dentro de otra, mirar solo la propia obligaba a releerlo todo.
pub fn known(connection: &mut Connection) -> AppResult<HashMap<String, (String, i64)>> {
    let mut statement = connection.prepare("SELECT path, folder, mtime FROM tracks")?;
    let rows = statement.query_map([], |r| Ok((r.get(0)?, (r.get(1)?, r.get(2)?))))?;
    Ok(rows.collect::<Result<_, _>>()?)
}

pub fn remove(connection: &mut Connection, paths: &[String]) -> AppResult<()> {
    let transaction = connection.transaction()?;
    for path in paths {
        transaction.execute("DELETE FROM tracks WHERE path = ?1", [path])?;
    }
    transaction.commit()?;
    Ok(())
}

pub fn folders(connection: &mut Connection) -> AppResult<Vec<String>> {
    let mut statement = connection.prepare("SELECT path FROM folders ORDER BY path")?;
    let rows = statement.query_map([], |r| r.get(0))?;
    Ok(rows.collect::<Result<_, _>>()?)
}

pub fn add_folder(connection: &mut Connection, path: &str) -> AppResult<()> {
    connection.execute("INSERT OR IGNORE INTO folders VALUES(?1)", [path])?;
    Ok(())
}

/// Quita la carpeta de la biblioteca; no borra ningún archivo.
pub fn remove_folder(connection: &mut Connection, path: &str) -> AppResult<()> {
    connection.execute("DELETE FROM folders WHERE path = ?1", [path])?;
    connection.execute("DELETE FROM tracks WHERE folder = ?1", [path])?;
    connection.execute("DELETE FROM excluded WHERE folder = ?1", [path])?;
    Ok(())
}
