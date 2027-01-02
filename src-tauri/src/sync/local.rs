//! Brings the database and the shared state together, all in one transaction.

use std::collections::BTreeMap;

use rusqlite::{Connection, OptionalExtension};
use serde::{Deserialize, Serialize};
use serde_json::Value;

use super::apply::apply;
use super::capture::capture;
use super::keys::hex;
use super::seen::capture_settings;
use super::stamp::Conflict;
use super::state::{Resume, Shared};
use crate::error::AppResult;
use crate::model::Track;

pub const FAVORITES: &str = "favorites";
/// Clashes kept waiting for an answer.
const CONFLICTS: usize = 50;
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
    /// Online song each file of this device was matched with.
    pub stands: BTreeMap<String, String>,
    /// The other devices, as last read.
    pub peers: BTreeMap<String, Peer>,
    /// Fingerprint of the last copy the server took from this device.
    pub sent: String,
    /// Waiting for the user to choose.
    pub conflicts: Vec<Conflict>,
    /// Day (UTC) and requests made in it.
    pub spent: (i64, u32),
}

#[derive(Clone, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Peer {
    pub rev: u64,
    pub name: String,
    pub resume: Option<Resume>,
}

#[derive(Clone)]
pub struct Now {
    /// Short id of this device in the stamps.
    pub device: String,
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

/// Tells whether two copies say the same.
pub fn fingerprint(shared: &Shared) -> AppResult<String> {
    let json = serde_json::to_vec(shared)?;
    let hash = ring::digest::digest(&ring::digest::SHA256, &json);
    Ok(hex(&hash.as_ref()[..16]))
}

/// Notes what changed here and returns this device's copy, without adding anything.
pub fn prepare(db: &mut Connection, now: &Now) -> AppResult<Shared> {
    let transaction = db.transaction()?;
    let mut local = load(&transaction)?;
    let history = enabled_history(&transaction)?;
    capture(&transaction, &mut local, now, history)?;
    capture_settings(&transaction, &mut local, now, false)?;
    save(&transaction, &local)?;
    transaction.commit()?;
    Ok(local.shared)
}

/// Keeps the clashes still waiting: an older one is settled once the value changes again.
fn note(local: &mut Local, found: Vec<Conflict>) {
    for new in found {
        local.conflicts.retain(|c| !c.same_place(&new));
        local.conflicts.push(new);
    }
    let conflicts = std::mem::take(&mut local.conflicts);
    local.conflicts = conflicts
        .into_iter()
        .filter(|c| {
            local
                .shared
                .stamp_of(c)
                .is_some_and(|s| s.at == c.options[0].at)
        })
        .collect();
    let extra = local.conflicts.len().saturating_sub(CONFLICTS);
    local.conflicts.drain(..extra);
}

/// Notes what changed here, adds what the others have, and writes the result.
pub fn exchange(db: &mut Connection, remotes: &[Shared], now: &Now) -> AppResult<Outcome> {
    let transaction = db.transaction()?;
    let mut local = load(&transaction)?;
    let history = enabled_history(&transaction)?;
    // Deletions of lists this device has not met count before it names its own.
    for remote in remotes {
        for (uid, list) in &remote.lists {
            if list.deleted && !local.ids.contains_key(uid) {
                local.shared.lists.entry(uid.clone()).or_default().deleted = true;
            }
        }
    }
    let first = local.shared.name.is_empty();
    let mut twins = capture(&transaction, &mut local, now, history)?;
    if !first {
        capture_settings(&transaction, &mut local, now, false)?;
    }
    let nothing_new = !first && local.sent == fingerprint(&local.shared)?;
    let mut found = Vec::new();
    for remote in remotes {
        found.extend(local.shared.merge(remote));
    }
    note(&mut local, found);
    if first {
        capture_settings(&transaction, &mut local, now, true)?;
    }
    let (changed, settings) = apply(&transaction, &mut local, &mut twins, history)?;
    // What just arrived is already on the server: sending it back would be a wasted write.
    if nothing_new {
        local.sent = fingerprint(&local.shared)?;
    }
    save(&transaction, &local)?;
    transaction.commit()?;
    Ok(Outcome {
        upload: local.shared,
        settings,
        changed,
    })
}

/// The user's answer to a clash. It counts as a new change, so no other device asks again.
pub fn choose(db: &mut Connection, key: &str, option: usize, now: &Now) -> AppResult<Outcome> {
    let transaction = db.transaction()?;
    let mut local = load(&transaction)?;
    let history = enabled_history(&transaction)?;
    let mut twins = capture(&transaction, &mut local, now, history)?;
    capture_settings(&transaction, &mut local, now, false)?;
    note(&mut local, Vec::new());
    let found = local.conflicts.iter().position(|c| c.key() == key);
    if let Some(at) = found.filter(|_| option < 2) {
        let conflict = local.conflicts.remove(at);
        let value = &conflict.options[option].value;
        local.shared.set(&conflict, value, &now.device, now.at);
    }
    let (changed, settings) = apply(&transaction, &mut local, &mut twins, history)?;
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
