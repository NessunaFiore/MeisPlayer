//! Notes what changed on this device since the last time.

use std::collections::{BTreeMap, HashSet};

use ring::digest;
use rusqlite::{params, Connection};

use super::apply::tracks;
use super::keys::hex;
use super::local::{Local, Now, FAVORITES};
use super::stamp::Stamp;
use super::state::{Item, Resume, Shared};
use super::twins::Twins;
use crate::error::AppResult;
use crate::model::Track;

/// Two devices that made a list with the same name mean the same list: both give it the same id.
fn base(name: &str, remote: Option<&str>) -> String {
    if let Some(remote) = remote {
        return format!("yt:{remote}");
    }
    let name = name.trim().to_lowercase();
    let hash = digest::digest(&digest::SHA256, name.as_bytes());
    format!("n:{}", hex(&hash.as_ref()[..12]))
}

/// A deleted list never comes back, so making it again starts the next one. Devices agree on which.
fn free(shared: &Shared, ids: &BTreeMap<String, u32>, base: &str) -> String {
    let taken = |uid: &String| {
        ids.contains_key(uid) || shared.lists.get(uid).is_some_and(|list| list.deleted)
    };
    let mut uid = base.to_owned();
    let mut copy = 0;
    while taken(&uid) {
        copy += 1;
        uid = format!("{base}#{copy}");
    }
    uid
}

type Found = (u32, String, Option<String>, Option<String>);

fn capture_lists(
    db: &Connection,
    local: &mut Local,
    twins: &mut Twins,
    now: &Now,
) -> AppResult<()> {
    let mut statement =
        db.prepare("SELECT id, name, system_kind, ytmusic_playlist_id FROM playlists ORDER BY id")?;
    let found = statement
        .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)))?
        .collect::<Result<Vec<Found>, _>>()?;
    let here: HashSet<u32> = found.iter().map(|(id, ..)| *id).collect();
    // First the lists that are gone: a new one with the same name is not the same list.
    let gone: Vec<String> = local
        .ids
        .iter()
        .filter(|(_, id)| !here.contains(id))
        .map(|(uid, _)| uid.clone())
        .collect();
    for uid in gone {
        local.ids.remove(&uid);
        if let Some(list) = local.shared.lists.get_mut(&uid) {
            list.deleted = true;
        }
    }
    for (id, name, kind, remote) in found {
        let known = local.ids.iter().find(|(_, i)| **i == id);
        let uid = match (kind.as_deref(), known) {
            (Some(FAVORITES), _) => FAVORITES.to_owned(),
            (_, Some((uid, _))) => uid.clone(),
            _ => free(&local.shared, &local.ids, &base(&name, remote.as_deref())),
        };
        local.ids.insert(uid.clone(), id);
        let list = local.shared.lists.entry(uid.clone()).or_default();
        // Each language has its own word for favorites.
        if uid != FAVORITES && list.name != name {
            list.name = name;
            list.named.touch(&now.device, now.at);
        }
        let all = tracks(db, id)?;
        local.stands.extend(twins.pair(&all, list));
        let mut seen = HashSet::new();
        let songs: Vec<Track> = all
            .iter()
            .filter_map(|t| twins.travelling(t))
            .filter(|t| seen.insert(t.id.clone()))
            .collect();
        let ids: Vec<String> = songs.iter().map(|t| t.id.clone()).collect();
        let before: Vec<String> = list.live().iter().map(|t| t.id.clone()).collect();
        for track in songs {
            match list.items.get_mut(&track.id) {
                Some(item) if !item.removed => {}
                Some(item) => {
                    item.removed = false;
                    item.track = Some(track);
                    item.stamp.touch(&now.device, now.at);
                }
                None => {
                    let item = Item {
                        stamp: Stamp::new(&now.device, now.at),
                        removed: false,
                        track: Some(track.clone()),
                    };
                    list.items.insert(track.id, item);
                }
            }
        }
        for gone in before.iter().filter(|id| !seen.contains(*id)) {
            if let Some(item) = list.items.get_mut(gone) {
                item.removed = true;
                item.stamp.touch(&now.device, now.at);
            }
        }
        // Adding or removing is not reordering: compare only what both have.
        let kept: HashSet<&String> = before.iter().collect();
        let moved = !ids
            .iter()
            .filter(|id| kept.contains(id))
            .eq(before.iter().filter(|id| seen.contains(*id)));
        if moved {
            list.ordered_at = now.at.max(list.ordered_at + 1);
        }
        list.order = ids;
    }
    Ok(())
}

fn capture_plays(db: &Connection, shared: &mut Shared, twins: &Twins) -> AppResult<()> {
    for (table, column, skip) in [
        ("play_history", "played_at", false),
        ("skips", "skipped_at", true),
    ] {
        let sql = format!("SELECT {column}, track FROM {table} WHERE {column} > ?1");
        let mut statement = db.prepare(&sql)?;
        let rows = statement.query_map(params![shared.cleared_at], |r| {
            Ok((r.get::<_, i64>(0)?, r.get::<_, String>(1)?))
        })?;
        for row in rows {
            let (at, json) = row?;
            let Some(track) = twins.travelling(&serde_json::from_str(&json)?) else {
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

fn capture_resume(shared: &mut Shared, twins: &Twins, now: &Now) {
    let Some((tracks, position_ms)) = &now.resume else {
        return;
    };
    // The position belongs to the current song: if that one cannot travel, nothing changes.
    if tracks.first().and_then(|t| twins.travelling(t)).is_none() {
        return;
    }
    let tracks: Vec<Track> = tracks.iter().filter_map(|t| twins.travelling(t)).collect();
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

/// Everything except the settings, which depend on whether it is the first time.
pub fn capture(db: &Connection, local: &mut Local, now: &Now, history: bool) -> AppResult<Twins> {
    let mut twins = Twins::load(db, &local.stands)?;
    capture_lists(db, local, &mut twins, now)?;
    if history {
        capture_plays(db, &mut local.shared, &twins)?;
    }
    capture_resume(&mut local.shared, &twins, now);
    local.shared.name.clone_from(&now.name);
    let names = &mut local.shared.devices;
    names.insert(now.device.clone(), now.name.clone());
    local.shared.trim();
    Ok(twins)
}
