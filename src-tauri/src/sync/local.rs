//! Brings the database and the shared state together, all in one transaction.

use std::collections::BTreeMap;

use rusqlite::{params, Connection, OptionalExtension};
use serde::{Deserialize, Serialize};
use serde_json::Value;

use super::apply::{apply, tracks};
use super::keys::hex;
use super::seen::capture_settings;
use super::state::{portable, Resume, Shared};
use crate::error::AppResult;
use crate::link::crypto::random;
use crate::model::Track;

pub const FAVORITES: &str = "favorites";
/// Settings that mean the same on every device.
pub const SETTINGS: [&str; 7] = [
    "language",
    "theme",
    "customPrimary",
    "customSecondary",
    "font",
    "autoQueue",
    "lyricsOnline",
];

/// What was agreed last time, and which local list is each shared one.
#[derive(Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Local {
    pub shared: Shared,
    pub ids: BTreeMap<String, u32>,
    /// Each setting as the database had it at the last round.
    pub seen: BTreeMap<String, Value>,
    /// The last "continue here" offers the user answered, and the newest of them.
    pub answered: Vec<String>,
    pub answered_at: i64,
}

pub struct Now {
    pub name: String,
    /// What the player holds: current song onwards, and its position.
    pub resume: Option<(Vec<Track>, u32)>,
    pub playing: bool,
    /// Milliseconds since 1970.
    pub at: i64,
}

pub struct Outcome {
    pub upload: Shared,
    /// Settings the group changed, already saved; the running app has to pick them up.
    pub settings: Vec<(String, Value)>,
    /// Lists or history changed here.
    pub changed: bool,
}

pub fn load(db: &Connection) -> AppResult<Local> {
    let text: Option<String> = db
        .query_row("SELECT state FROM sync_state WHERE id = 1", [], |r| {
            r.get(0)
        })
        .optional()?;
    Ok(match text {
        Some(text) => serde_json::from_str(&text)?,
        None => Local::default(),
    })
}

pub fn save(db: &Connection, local: &Local) -> AppResult<()> {
    db.execute(
        "INSERT INTO sync_state(id, state) VALUES(1, ?1)
         ON CONFLICT(id) DO UPDATE SET state = excluded.state",
        [serde_json::to_string(local)?],
    )?;
    Ok(())
}

/// Leaving the group: the next one starts as a plain union.
pub fn forget(db: &mut Connection) -> AppResult<()> {
    db.execute("DELETE FROM sync_state", [])?;
    Ok(())
}

/// The user cleared the history: tell the other devices. `at` is in seconds.
pub fn forget_history(db: &mut Connection, at: i64) -> AppResult<()> {
    let mut local = load(db)?;
    local.shared.cleared_at = local.shared.cleared_at.max(at);
    local.shared.plays.clear();
    local.shared.skips.clear();
    save(db, &local)
}

fn enabled_history(db: &Connection) -> AppResult<bool> {
    let value: Option<String> = db
        .query_row(
            "SELECT value FROM settings WHERE key = 'historyEnabled'",
            [],
            |r| r.get(0),
        )
        .optional()?;
    Ok(value.as_deref() != Some("false"))
}

/// A deleted list never comes back, so importing it again starts the next one. Devices agree on which.
fn imported(shared: &Shared, remote: &str) -> String {
    let deleted = |uid: &String| shared.lists.get(uid).is_some_and(|l| l.deleted);
    let mut uid = format!("yt:{remote}");
    let mut copy = 0;
    while deleted(&uid) {
        copy += 1;
        uid = format!("yt:{remote}#{copy}");
    }
    uid
}

fn capture_lists(db: &Connection, local: &mut Local, at: i64) -> AppResult<()> {
    let mut statement =
        db.prepare("SELECT id, name, system_kind, ytmusic_playlist_id FROM playlists")?;
    let found = statement
        .query_map([], |r| {
            Ok((
                r.get::<_, u32>(0)?,
                r.get::<_, String>(1)?,
                r.get::<_, Option<String>>(2)?,
                r.get::<_, Option<String>>(3)?,
            ))
        })?
        .collect::<Result<Vec<_>, _>>()?;
    let mut present = Vec::new();
    for (id, name, kind, remote) in found {
        let known = local
            .ids
            .iter()
            .find(|(_, i)| **i == id)
            .map(|(u, _)| u.clone());
        let uid = match (kind.as_deref(), known, remote) {
            (Some(FAVORITES), _, _) => FAVORITES.to_owned(),
            (_, Some(uid), _) => uid,
            (_, None, Some(remote)) => imported(&local.shared, &remote),
            (_, None, None) => hex(&random::<16>()?),
        };
        local.ids.insert(uid.clone(), id);
        present.push(uid.clone());
        let list = local.shared.lists.entry(uid).or_default();
        if list.name != name {
            list.name = name;
            list.named_at = at;
        }
        let songs: Vec<Track> = tracks(db, id)?.iter().filter_map(portable).collect();
        let now: Vec<String> = songs.iter().map(|t| t.id.clone()).collect();
        let before: Vec<String> = list.live().iter().map(|t| t.id.clone()).collect();
        for track in songs {
            let item = list.items.get(&track.id);
            if item.is_none_or(|i| i.removed) {
                let item = super::state::Item {
                    at,
                    removed: false,
                    track: Some(track.clone()),
                };
                list.items.insert(track.id, item);
            }
        }
        for gone in before.iter().filter(|id| !now.contains(id)) {
            if let Some(item) = list.items.get_mut(gone) {
                item.removed = true;
                item.at = at;
            }
        }
        // Adding or removing is not reordering: compare only what both have.
        let moved = !now
            .iter()
            .filter(|id| before.contains(id))
            .eq(before.iter().filter(|id| now.contains(id)));
        if moved {
            list.ordered_at = at;
        }
        list.order = now;
    }
    let gone: Vec<String> = local
        .ids
        .keys()
        .filter(|uid| !present.contains(uid))
        .cloned()
        .collect();
    for uid in gone {
        local.ids.remove(&uid);
        if let Some(list) = local.shared.lists.get_mut(&uid) {
            list.deleted = true;
        }
    }
    Ok(())
}

fn capture_plays(db: &Connection, shared: &mut Shared) -> AppResult<()> {
    for (sql, skip) in [
        (
            "SELECT played_at, track FROM play_history WHERE played_at > ?1",
            false,
        ),
        (
            "SELECT skipped_at, track FROM skips WHERE skipped_at > ?1",
            true,
        ),
    ] {
        let mut statement = db.prepare(sql)?;
        let rows = statement.query_map(params![shared.cleared_at], |r| {
            Ok((r.get::<_, i64>(0)?, r.get::<_, String>(1)?))
        })?;
        for row in rows {
            let (at, json) = row?;
            let Some(track) = portable(&serde_json::from_str(&json)?) else {
                continue;
            };
            if skip {
                shared.add_skip(at, track);
            } else {
                shared.add_play(at, track);
            }
        }
    }
    Ok(())
}

fn capture_resume(shared: &mut Shared, now: &Now) {
    let Some((tracks, position_ms)) = &now.resume else {
        return;
    };
    // The position belongs to the current song: if that one cannot travel, nothing changes.
    if tracks.first().and_then(portable).is_none() {
        return;
    }
    let tracks: Vec<Track> = tracks.iter().filter_map(portable).collect();
    let Some(first) = tracks.first() else {
        return;
    };
    // An idle player must not look like the latest one: the date moves only when it moved.
    let previous = shared.resume.as_ref();
    if previous.is_none() && !now.playing {
        return;
    }
    let same_song = previous.filter(|r| r.tracks.first().is_some_and(|t| t.id == first.id));
    if same_song.is_some_and(|r| r.position_ms == *position_ms) {
        return;
    }
    let since = same_song.map_or(now.at, |r| r.since);
    shared.resume = Some(Resume {
        tracks,
        position_ms: *position_ms,
        at: now.at,
        since,
    });
}

/// Notes what changed here, adds what the others have, and writes the result.
pub fn exchange(db: &mut Connection, remotes: &[Shared], now: Now) -> AppResult<Outcome> {
    let transaction = db.transaction()?;
    let mut local = load(&transaction)?;
    let history = enabled_history(&transaction)?;
    // Deletions of lists this device has not met count before it names its own imports.
    for remote in remotes {
        for (uid, list) in &remote.lists {
            if list.deleted && !local.ids.contains_key(uid) {
                local.shared.lists.entry(uid.clone()).or_default().deleted = true;
            }
        }
    }
    capture_lists(&transaction, &mut local, now.at)?;
    if history {
        capture_plays(&transaction, &mut local.shared)?;
    }
    let first = local.shared.name.is_empty();
    if !first {
        capture_settings(&transaction, &mut local, Some(now.at))?;
    }
    capture_resume(&mut local.shared, &now);
    local.shared.name = now.name;
    for remote in remotes {
        local.shared.merge(remote);
    }
    local.shared.trim();
    if first {
        capture_settings(&transaction, &mut local, None)?;
    }
    let (changed, settings) = apply(&transaction, &mut local, history)?;
    save(&transaction, &local)?;
    transaction.commit()?;
    Ok(Outcome {
        upload: local.shared,
        settings,
        changed,
    })
}

#[cfg(test)]
#[path = "local_tests.rs"]
pub(super) mod tests;
