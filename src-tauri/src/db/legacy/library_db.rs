//! `library.db`: carpetas, pistas, listas y el estado del reproductor.

use std::collections::HashMap;
use std::path::Path;

use rusqlite::{Connection, OpenFlags};
use serde_json::Value;

use crate::error::AppResult;
use crate::library::{playlists, repo};
use crate::model::{QueueItem, RepeatMode, Track};
use crate::player::Saved;

/// Copia la base y sus archivos auxiliares para no tocar el original.
fn copy(source: &Path, scratch: &Path) -> AppResult<std::path::PathBuf> {
    std::fs::create_dir_all(scratch)?;
    let target = scratch.join("library-v5.db");
    for suffix in ["", "-wal", "-shm"] {
        let mut from = source.as_os_str().to_owned();
        from.push(suffix);
        let mut to = target.as_os_str().to_owned();
        to.push(suffix);
        if Path::new(&from).exists() {
            std::fs::copy(from, to)?;
        }
    }
    Ok(target)
}

fn entries(old: &Connection) -> AppResult<Vec<repo::Entry>> {
    let mut statement = old.prepare(
        "SELECT path, folder, title, artist, album, album_artist, track_no, duration, mtime,
                cover_key FROM tracks",
    )?;
    let text = |r: &rusqlite::Row, i| r.get::<_, Option<String>>(i).map(Option::unwrap_or_default);
    let rows = statement.query_map([], |r| {
        let duration: Option<f64> = r.get(7)?;
        let mtime: Option<f64> = r.get(8)?;
        Ok(repo::Entry {
            path: r.get(0)?,
            folder: text(r, 1)?,
            title: text(r, 2)?,
            artist: text(r, 3)?,
            album: text(r, 4)?,
            album_artist: text(r, 5)?,
            track_no: r.get::<_, Option<u32>>(6)?.unwrap_or(0),
            duration_ms: (duration.unwrap_or(0.0) * 1000.0) as u32,
            // Segundos enteros, como los compara el escáner.
            mtime: mtime.unwrap_or(0.0) as i64,
            cover_key: text(r, 9)?,
        })
    })?;
    Ok(rows.collect::<Result<_, _>>()?)
}

fn settings(old: &Connection) -> AppResult<HashMap<String, Value>> {
    let mut statement = old.prepare("SELECT key, value FROM kv")?;
    let rows = statement.query_map([], |r| {
        Ok((r.get::<_, String>(0)?, r.get::<_, Option<String>>(1)?))
    })?;
    let mut found = HashMap::new();
    for row in rows {
        let (key, raw) = row?;
        if let Some(value) = raw.and_then(|text| serde_json::from_str(&text).ok()) {
            found.insert(key, value);
        }
    }
    Ok(found)
}

/// Cola, pista, posición, volumen y modos, si la versión 6 aún no tiene los suyos.
fn playback(
    connection: &mut Connection,
    kv: &HashMap<String, Value>,
    tracks: &HashMap<String, Track>,
) -> AppResult<()> {
    if crate::player::load(connection)?.is_some() {
        return Ok(());
    }
    let paths = kv.get("last_queue_paths").and_then(Value::as_array);
    let items: Vec<QueueItem> = paths
        .into_iter()
        .flatten()
        .filter_map(|path| tracks.get(&repo::local_id(path.as_str()?)))
        .enumerate()
        .map(|(index, track)| QueueItem {
            item_id: format!("q{}", index + 1),
            track: track.clone(),
        })
        .collect();
    let last = kv
        .get("last_track_path")
        .and_then(Value::as_str)
        .map(repo::local_id);
    let current = items
        .iter()
        .find(|item| Some(&item.track.id) == last.as_ref())
        .map(|item| item.item_id.clone());
    let number = |key: &str| kv.get(key).and_then(Value::as_f64);
    let repeat = match kv.get("repeat_mode").and_then(Value::as_str) {
        Some("all") => RepeatMode::All,
        Some("one") => RepeatMode::One,
        _ => RepeatMode::Off,
    };
    let saved = Saved::imported(
        items,
        current,
        number("last_position_ms").unwrap_or(0.0) as u32,
        kv.get("shuffle").and_then(Value::as_bool).unwrap_or(false),
        repeat,
        (number("volume").unwrap_or(70.0) / 100.0) as f32,
    );
    crate::player::save(connection, &saved)
}

pub fn import(connection: &mut Connection, source: &Path, scratch: &Path) -> AppResult<()> {
    if !source.exists() {
        return Ok(());
    }
    let copied = copy(source, scratch)?;
    let old = Connection::open_with_flags(&copied, OpenFlags::SQLITE_OPEN_READ_WRITE)?;
    let found = entries(&old)?;

    let folders: Vec<String> = {
        let mut statement = old.prepare("SELECT path FROM folders")?;
        let rows = statement.query_map([], |r| r.get(0))?;
        rows.collect::<Result<_, _>>()?
    };
    for folder in folders {
        repo::add_folder(connection, &folder)?;
    }
    repo::upsert(connection, &found)?;

    let covers_dir = source.with_file_name("covers");
    let tracks: HashMap<String, Track> = found
        .iter()
        .map(|entry| entry.track(&covers_dir))
        .map(|track| (track.id.clone(), track))
        .collect();
    let lists: Vec<(u32, String)> = {
        let mut statement = old.prepare("SELECT id, name FROM playlists")?;
        let rows = statement.query_map([], |r| Ok((r.get(0)?, r.get(1)?)))?;
        rows.collect::<Result<_, _>>()?
    };
    for (old_id, name) in lists {
        let mut statement =
            old.prepare("SELECT path FROM playlist_tracks WHERE playlist_id = ?1 ORDER BY pos")?;
        let rows = statement.query_map([old_id], |r| r.get::<_, String>(0))?;
        let mut content = Vec::new();
        for path in rows {
            content.extend(tracks.get(&repo::local_id(&path?)).cloned());
        }
        let id = playlists::create(connection, &name)?;
        playlists::add(connection, id, content)?;
    }
    playback(connection, &settings(&old)?, &tracks)?;
    drop(old);
    let _ = std::fs::remove_dir_all(scratch);
    Ok(())
}
