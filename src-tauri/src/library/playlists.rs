//! Listas de canciones locales y remotas. "Favoritos" es fija y va primera.

use std::path::Path;

use rusqlite::{params, Connection, OptionalExtension};
use serde::Serialize;
use ts_rs::TS;

use crate::error::{AppError, AppResult};
use crate::model::{ListRef, Track};

#[derive(Debug, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct PlaylistSummary {
    pub id: u32,
    pub name: String,
    pub tracks: u32,
    pub cover_url: Option<String>,
    pub favorites: bool,
    pub source: Option<String>,
}

fn name_of(name: &str) -> AppResult<&str> {
    Some(name.trim())
        .filter(|n| !n.is_empty())
        .ok_or(AppError::InvalidInput("la lista necesita un nombre"))
}

pub fn create(connection: &mut Connection, name: &str) -> AppResult<u32> {
    connection.execute(
        "INSERT INTO playlists(name, created_at) VALUES(?1, unixepoch())",
        [name_of(name)?],
    )?;
    Ok(connection.last_insert_rowid() as u32)
}

pub fn rename(connection: &mut Connection, id: u32, name: &str) -> AppResult<()> {
    connection.execute(
        "UPDATE playlists SET name = ?2 WHERE id = ?1 AND system_kind IS NULL",
        params![id, name_of(name)?],
    )?;
    Ok(())
}

pub fn delete(connection: &mut Connection, id: u32) -> AppResult<()> {
    let removed = connection.execute(
        "DELETE FROM playlists WHERE id = ?1 AND system_kind IS NULL",
        [id],
    )?;
    if removed > 0 {
        connection.execute("DELETE FROM playlist_items WHERE playlist_id = ?1", [id])?;
    }
    Ok(())
}

pub fn set_cover(connection: &mut Connection, id: u32, path: Option<&str>) -> AppResult<()> {
    connection.execute(
        "UPDATE playlists SET cover_path = ?2 WHERE id = ?1",
        params![id, path],
    )?;
    Ok(())
}

pub fn list(connection: &mut Connection, covers: &Path) -> AppResult<Vec<PlaylistSummary>> {
    let mut statement = connection.prepare(
        "SELECT p.id, p.name, count(i.pos), p.system_kind, p.cover_path,
                (SELECT json_extract(s.track, '$.coverUrl') FROM playlist_items f
                 JOIN saved_tracks s ON s.id = f.track_id
                 WHERE f.playlist_id = p.id ORDER BY f.pos LIMIT 1),
                p.ytmusic_playlist_id
         FROM playlists p LEFT JOIN playlist_items i ON i.playlist_id = p.id
         GROUP BY p.id ORDER BY p.system_kind IS NULL, p.name COLLATE NOCASE",
    )?;
    let rows = statement.query_map([], |r| {
        let kind: Option<String> = r.get(3)?;
        let chosen: Option<String> = r.get(4)?;
        // Una portada elegida por el usuario manda sobre la de la primera canción.
        let chosen = chosen
            .filter(|path| covers.join(path).exists())
            .map(|file| format!("http://cover.localhost/list/{file}"));
        Ok(PlaylistSummary {
            id: r.get(0)?,
            name: r.get(1)?,
            tracks: r.get(2)?,
            cover_url: chosen.or(r.get(5)?),
            favorites: kind.as_deref() == Some("favorites"),
            source: r.get(6)?,
        })
    })?;
    Ok(rows.collect::<Result<_, _>>()?)
}

pub fn tracks(connection: &mut Connection, id: u32) -> AppResult<Vec<Track>> {
    let mut statement = connection.prepare(
        "SELECT s.track FROM playlist_items i JOIN saved_tracks s ON s.id = i.track_id
         WHERE i.playlist_id = ?1 ORDER BY i.pos",
    )?;
    let rows = statement.query_map([id], |r| r.get::<_, String>(0))?;
    let mut found = Vec::new();
    for row in rows {
        found.push(serde_json::from_str(&row?)?);
    }
    Ok(found)
}

/// Sustituye el contenido; las repetidas se descartan.
pub fn replace(connection: &mut Connection, id: u32, tracks: &[Track]) -> AppResult<()> {
    let transaction = connection.transaction()?;
    transaction.execute("DELETE FROM playlist_items WHERE playlist_id = ?1", [id])?;
    let mut seen = std::collections::HashSet::new();
    let unique = tracks.iter().filter(|t| seen.insert(t.id.as_str()));
    for (position, track) in (0u32..).zip(unique) {
        transaction.execute(
            "INSERT OR REPLACE INTO saved_tracks VALUES(?1, ?2)",
            params![track.id, serde_json::to_string(track)?],
        )?;
        transaction.execute(
            "INSERT INTO playlist_items VALUES(?1, ?2, ?3)",
            params![id, position, track.id],
        )?;
    }
    transaction.commit()?;
    Ok(())
}

pub fn add(connection: &mut Connection, id: u32, added: Vec<Track>) -> AppResult<()> {
    let mut all = tracks(connection, id)?;
    all.extend(added);
    replace(connection, id, &all)
}

pub fn remove(connection: &mut Connection, id: u32, track_id: &str) -> AppResult<()> {
    let mut all = tracks(connection, id)?;
    all.retain(|t| t.id != track_id);
    replace(connection, id, &all)
}

pub fn move_track(connection: &mut Connection, id: u32, from: usize, to: usize) -> AppResult<()> {
    let mut all = tracks(connection, id)?;
    if from >= all.len() || to >= all.len() {
        return Err(AppError::InvalidInput("posición fuera de la lista"));
    }
    let track = all.remove(from);
    all.insert(to, track);
    replace(connection, id, &all)
}

pub fn favorites_id(connection: &mut Connection) -> AppResult<u32> {
    Ok(connection.query_row(
        "SELECT id FROM playlists WHERE system_kind = 'favorites'",
        [],
        |r| r.get(0),
    )?)
}

/// Devuelve si la canción queda marcada como favorita.
pub fn toggle_favorite(connection: &mut Connection, track: Track) -> AppResult<bool> {
    let id = favorites_id(connection)?;
    let marked: Option<u32> = connection
        .query_row(
            "SELECT pos FROM playlist_items WHERE playlist_id = ?1 AND track_id = ?2",
            params![id, track.id],
            |r| r.get(0),
        )
        .optional()?;
    match marked {
        Some(_) => remove(connection, id, &track.id)?,
        None => add(connection, id, vec![track])?,
    }
    Ok(marked.is_none())
}

/// Crea o actualiza la copia de una lista remota: primero las suyas, en su orden, y detrás
/// las que ya había en la copia, para no perder las añadidas a mano.
pub fn import(
    connection: &mut Connection,
    remote_id: &str,
    name: &str,
    tracks: &[Track],
) -> AppResult<()> {
    connection.execute(
        "INSERT INTO playlists(name, ytmusic_playlist_id, created_at) VALUES(?1, ?2, unixepoch())
         ON CONFLICT(ytmusic_playlist_id) DO UPDATE SET name = excluded.name",
        params![name, remote_id],
    )?;
    let id: u32 = connection.query_row(
        "SELECT id FROM playlists WHERE ytmusic_playlist_id = ?1",
        [remote_id],
        |r| r.get(0),
    )?;
    let mut all = tracks.to_vec();
    all.extend(self::tracks(connection, id)?);
    replace(connection, id, &all)
}

/// Suma una canción a la copia de una lista remota; la crea si no existe. Si ya estaba, no cambia nada.
pub fn append(connection: &mut Connection, list: &ListRef, track: &Track) -> AppResult<()> {
    let transaction = connection.transaction()?;
    transaction.execute(
        "INSERT INTO playlists(name, ytmusic_playlist_id, created_at) VALUES(?1, ?2, unixepoch())
         ON CONFLICT(ytmusic_playlist_id) DO NOTHING",
        params![list.name, list.id],
    )?;
    let id: u32 = transaction.query_row(
        "SELECT id FROM playlists WHERE ytmusic_playlist_id = ?1",
        [&list.id],
        |r| r.get(0),
    )?;
    transaction.execute(
        "INSERT OR REPLACE INTO saved_tracks VALUES(?1, ?2)",
        params![track.id, serde_json::to_string(track)?],
    )?;
    transaction.execute(
        "INSERT INTO playlist_items
         SELECT ?1, (SELECT COALESCE(MAX(pos) + 1, 0) FROM playlist_items WHERE playlist_id = ?1), ?2
         WHERE NOT EXISTS (SELECT 1 FROM playlist_items WHERE playlist_id = ?1 AND track_id = ?2)",
        params![id, track.id],
    )?;
    transaction.commit()?;
    Ok(())
}

#[cfg(test)]
#[path = "playlists_tests.rs"]
mod tests;
