//! The lists of this computer as rows: making, removing and joining them.

use rusqlite::{params, Connection, OptionalExtension};

use super::apply::tracks;
use super::local::Local;
use super::state::List;
use super::twins::Twins;
use crate::error::AppResult;

pub fn exists(db: &Connection, id: u32) -> AppResult<bool> {
    let found = db.query_row("SELECT 1 FROM playlists WHERE id = ?1", [id], |_| Ok(()));
    Ok(found.optional()?.is_some())
}

/// `taken` are the lists here that are already one of the shared ones.
pub fn create(db: &Connection, list: &List, taken: &[u32]) -> AppResult<u32> {
    let mut source = list.source.as_ref();
    if let Some(known) = source {
        let sql = "SELECT id FROM playlists WHERE ytmusic_playlist_id = ?1";
        if let Some(id) = db.query_row(sql, [known], |r| r.get(0)).optional()? {
            if !taken.contains(&id) {
                return Ok(id);
            }
            source = None;
        }
    }
    db.execute(
        "INSERT INTO playlists(name, ytmusic_playlist_id, created_at) VALUES(?1, ?2, unixepoch())",
        params![list.name, source],
    )?;
    Ok(db.last_insert_rowid() as u32)
}

pub fn delete(db: &Connection, id: u32) -> AppResult<()> {
    db.execute("DELETE FROM playlist_items WHERE playlist_id = ?1", [id])?;
    db.execute(
        "DELETE FROM playlists WHERE id = ?1 AND system_kind IS NULL",
        [id],
    )?;
    Ok(())
}

/// A list that turned out to be another one: one of them stays here, with the songs of both.
pub fn follow(db: &Connection, local: &mut Local, twins: &Twins) -> AppResult<bool> {
    let mut changed = false;
    for uid in local.ids.keys().cloned().collect::<Vec<_>>() {
        let now = local.shared.resolve(&uid);
        if now == uid {
            continue;
        }
        if let Some(id) = local.ids.remove(&uid) {
            if let Some(stays) = local.ids.get(&now) {
                // The files only this device has are in no copy: they move by hand.
                for file in tracks(db, id)?.iter().filter(|t| twins.id(t).is_none()) {
                    db.execute(
                        "INSERT INTO playlist_items
                         SELECT ?1, COALESCE(MAX(pos) + 1, 0), ?2 FROM playlist_items
                         WHERE playlist_id = ?1 HAVING SUM(track_id = ?2) IS NOT 1",
                        params![stays, file.id],
                    )?;
                }
                delete(db, id)?;
                changed = true;
            } else {
                local.ids.insert(now, id);
            }
        }
    }
    Ok(changed)
}
