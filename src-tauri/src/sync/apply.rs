//! Writes the merged state into the database.

use std::collections::{BTreeMap, HashSet};

use rusqlite::{params, Connection, OptionalExtension};
use serde_json::Value;

use super::local::{Local, FAVORITES, SETTINGS};
use super::state::{List, PLAYS, SKIPS};
use super::twins::Twins;
use crate::error::AppResult;
use crate::model::{SettingsPatch, Track};

fn exists(db: &Connection, id: u32) -> AppResult<bool> {
    let found = db.query_row("SELECT 1 FROM playlists WHERE id = ?1", [id], |_| Ok(()));
    Ok(found.optional()?.is_some())
}

fn create(db: &Connection, uid: &str, name: &str) -> AppResult<u32> {
    let remote = uid.strip_prefix("yt:").and_then(|r| r.split('#').next());
    if let Some(remote) = remote {
        let sql = "SELECT id FROM playlists WHERE ytmusic_playlist_id = ?1";
        if let Some(id) = db.query_row(sql, [remote], |r| r.get(0)).optional()? {
            return Ok(id);
        }
    }
    db.execute(
        "INSERT INTO playlists(name, ytmusic_playlist_id, created_at) VALUES(?1, ?2, unixepoch())",
        params![name, remote],
    )?;
    Ok(db.last_insert_rowid() as u32)
}

/// Every song of a list, local files included.
pub fn tracks(db: &Connection, id: u32) -> AppResult<Vec<Track>> {
    let mut statement = db.prepare(
        "SELECT s.track FROM playlist_items i JOIN saved_tracks s ON s.id = i.track_id
         WHERE i.playlist_id = ?1 ORDER BY i.pos",
    )?;
    let rows = statement.query_map([id], |r| r.get::<_, String>(0))?;
    rows.map(|row| Ok(serde_json::from_str(&row?)?)).collect()
}

/// The agreed songs, with this device's files in place of the songs they are. A file nobody else
/// has keeps its place.
fn arrange(
    current: &[Track],
    agreed: &[&Track],
    newest: &BTreeMap<&str, (i64, &Track)>,
    twins: &Twins,
) -> Vec<Track> {
    let mut used = vec![false; current.len()];
    let mut result: Vec<Track> = Vec::with_capacity(agreed.len());
    for song in agreed {
        let file = current
            .iter()
            .position(|t| t.id != song.id && twins.id(t) == Some(&song.id));
        let online = current.iter().position(|t| t.id == song.id);
        let at = [file, online].into_iter().flatten().min();
        if let Some(at) = at {
            used[at] = true;
        }
        match at.filter(|at| Some(*at) == file) {
            Some(at) => result.push(current[at].clone()),
            None => result.push(
                newest
                    .get(song.id.as_str())
                    .map_or(*song, |(_, n)| n)
                    .clone(),
            ),
        }
    }
    for (position, track) in current.iter().enumerate() {
        let gone = twins
            .id(track)
            .is_some_and(|id| !agreed.iter().any(|t| t.id == id));
        if !used[position] && !gone {
            result.insert(position.min(result.len()), track.clone());
        }
    }
    result
}

/// Rewrites the songs only if they differ.
fn fill(
    db: &Connection,
    id: u32,
    list: &List,
    newest: &BTreeMap<&str, (i64, &Track)>,
    twins: &mut Twins,
    stands: &mut BTreeMap<String, String>,
) -> AppResult<bool> {
    let current = tracks(db, id)?;
    stands.extend(twins.pair(&current, list));
    let agreed: Vec<&Track> = list.live();
    let mut seen = HashSet::new();
    let mine = current
        .iter()
        .filter_map(|t| twins.id(t))
        .filter(|id| seen.insert(*id));
    if mine.eq(agreed.iter().map(|t| t.id.as_str())) {
        return Ok(false);
    }
    let result = arrange(&current, &agreed, newest, twins);
    db.execute("DELETE FROM playlist_items WHERE playlist_id = ?1", [id])?;
    for (position, track) in (0u32..).zip(&result) {
        db.execute(
            // Newer details arrive; what only this device has, like its cover, stays.
            "INSERT INTO saved_tracks VALUES(?1, ?2)
             ON CONFLICT(id) DO UPDATE SET track = json_patch(
               json_patch(track, json_patch('{}', excluded.track)),
               json_patch('{}', json_object(
                 'coverUrl', json_extract(track, '$.coverUrl'),
                 'coverKey', json_extract(track, '$.coverKey'))))",
            params![track.id, serde_json::to_string(track)?],
        )?;
        db.execute(
            "INSERT INTO playlist_items VALUES(?1, ?2, ?3)",
            params![id, position, track.id],
        )?;
    }
    Ok(true)
}

/// A song in several lists has one stored copy: the latest details of all of them.
fn newest(lists: &BTreeMap<String, List>) -> BTreeMap<&str, (i64, &Track)> {
    let mut found: BTreeMap<&str, (i64, &Track)> = BTreeMap::new();
    for (id, item) in lists.values().flat_map(|l| &l.items) {
        let Some(track) = item.track.as_ref().filter(|_| !item.removed) else {
            continue;
        };
        let at = item.stamp.at;
        if found.get(id.as_str()).is_none_or(|(known, _)| at > *known) {
            found.insert(id, (at, track));
        }
    }
    found
}

fn apply_lists(db: &Connection, local: &mut Local, twins: &mut Twins) -> AppResult<bool> {
    let mut changed = false;
    let newest = newest(&local.shared.lists);
    for (uid, list) in &local.shared.lists {
        let mut id = local.ids.get(uid).copied();
        if uid == FAVORITES {
            let sql = "SELECT id FROM playlists WHERE system_kind = 'favorites'";
            id = Some(db.query_row(sql, [], |r| r.get(0))?);
        } else if list.deleted {
            if let Some(id) = id {
                db.execute("DELETE FROM playlist_items WHERE playlist_id = ?1", [id])?;
                db.execute(
                    "DELETE FROM playlists WHERE id = ?1 AND system_kind IS NULL",
                    [id],
                )?;
                local.ids.remove(uid);
                changed = true;
            }
            continue;
        }
        let id = match id {
            Some(id) if exists(db, id)? => id,
            _ => {
                changed = true;
                create(db, uid, &list.name)?
            }
        };
        local.ids.insert(uid.clone(), id);
        changed |= db.execute(
            "UPDATE playlists SET name = ?2 WHERE id = ?1 AND system_kind IS NULL AND name <> ?2",
            params![id, list.name],
        )? > 0;
        changed |= fill(db, id, list, &newest, twins, &mut local.stands)?;
    }
    Ok(changed)
}

fn apply_plays(db: &Connection, local: &Local) -> AppResult<bool> {
    let shared = &local.shared;
    let mut changed = false;
    for (table, column, plays) in [
        ("play_history", "played_at", &shared.plays),
        ("skips", "skipped_at", &shared.skips),
    ] {
        changed |= db.execute(
            &format!("DELETE FROM {table} WHERE {column} <= ?1"),
            [shared.cleared_at],
        )? > 0;
        let find = format!(
            "SELECT 1 FROM {table} WHERE {column} = ?1
             AND (track_id = ?2 OR track_id LIKE 'local:%')"
        );
        for play in plays.values() {
            let known = db.query_row(&find, params![play.at, play.track.id], |_| Ok(()));
            if known.optional()?.is_some() {
                continue;
            }
            let json = serde_json::to_string(&play.track)?;
            if table == "play_history" {
                let artist = play.track.artists.first().cloned().unwrap_or_default();
                db.execute(
                    "INSERT INTO play_history(track_id, artist, track, played_at, received) VALUES(?1, ?2, ?3, ?4, 1)",
                    params![play.track.id, artist, json, play.at],
                )?;
            } else {
                db.execute(
                    "INSERT INTO skips(track_id, track, skipped_at) VALUES(?1, ?2, ?3)",
                    params![play.track.id, json, play.at],
                )?;
            }
            changed = true;
        }
        let keep = if table == "play_history" {
            PLAYS
        } else {
            SKIPS
        };
        changed |= db.execute(
            &format!(
                "DELETE FROM {table} WHERE id NOT IN
                 (SELECT id FROM {table} ORDER BY {column} DESC, id DESC LIMIT {keep})"
            ),
            [],
        )? > 0;
    }
    Ok(changed)
}

/// Saved in the same transaction: there is never a moment where the group's value is agreed but not here.
fn apply_settings(db: &Connection, local: &mut Local) -> AppResult<Vec<(String, Value)>> {
    let mut saved = Vec::new();
    for (key, setting) in &local.shared.settings {
        if !SETTINGS.contains(&key.as_str()) {
            continue;
        }
        let raw: Option<String> = db
            .query_row("SELECT value FROM settings WHERE key = ?1", [key], |r| {
                r.get(0)
            })
            .optional()?;
        let here = raw.and_then(|raw| serde_json::from_str::<Value>(&raw).ok());
        if here.as_ref() == Some(&setting.value) {
            continue;
        }
        let object = serde_json::Map::from_iter([(key.clone(), setting.value.clone())]);
        // A value this version does not know, or a broken one, is left alone.
        let Ok(patch) = serde_json::from_value::<SettingsPatch>(object.into()) else {
            continue;
        };
        if crate::settings::write(db, patch).is_err() {
            continue;
        }
        local.seen.insert(key.clone(), setting.value.clone());
        saved.push((key.clone(), setting.value.clone()));
    }
    Ok(saved)
}

pub fn apply(
    db: &Connection,
    local: &mut Local,
    twins: &mut Twins,
    history: bool,
) -> AppResult<(bool, Vec<(String, Value)>)> {
    let mut changed = apply_lists(db, local, twins)?;
    if history {
        changed |= apply_plays(db, local)?;
    }
    Ok((changed, apply_settings(db, local)?))
}

#[cfg(test)]
#[path = "apply_tests.rs"]
mod tests;
