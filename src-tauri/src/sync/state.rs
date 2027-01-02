//! What devices share, and how two copies become one.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};
use serde_json::Value;

use super::stamp::{settle, Choice, Conflict, Kind, Stamp};
use crate::model::{Track, TrackRef};

pub const PLAYS: usize = 2000;
pub const SKIPS: usize = 500;

/// Everything one device uploads. Merging is commutative, so any order gives the same result.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct Shared {
    /// Name of the device that wrote this copy.
    pub name: String,
    /// How each device calls itself, by its id in the stamps.
    pub devices: BTreeMap<String, String>,
    /// Tells this group from any other, even after its key changes.
    pub family: String,
    /// Only the writer's own; never merged.
    pub resume: Option<Resume>,
    pub lists: BTreeMap<String, List>,
    /// Keyed by time and track, so the oldest come first.
    pub plays: BTreeMap<String, Play>,
    pub skips: BTreeMap<String, Play>,
    pub cleared_at: i64,
    pub settings: BTreeMap<String, Setting>,
    /// Left behind when the group changes its secret: the new one, sealed for each linked phone.
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    pub moved: BTreeMap<String, String>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Resume {
    /// The song that was playing and the ones after it.
    pub tracks: Vec<Track>,
    pub position_ms: u32,
    /// Milliseconds since 1970.
    pub at: i64,
    /// When this song became the current one: tells a new listen from the same one going on.
    #[serde(default)]
    pub since: i64,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct List {
    pub name: String,
    pub named: Stamp,
    /// Where it was imported from.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub source: Option<String>,
    /// A list never comes back: its id is not reused.
    pub deleted: bool,
    /// Turned out to be the same list as this other one, which has everything now.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub into: Option<String>,
    pub items: BTreeMap<String, Item>,
    pub order: Vec<String>,
    pub ordered_at: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Item {
    pub stamp: Stamp,
    pub removed: bool,
    pub track: Option<Track>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Play {
    /// Seconds since 1970.
    pub at: i64,
    pub track: Track,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Setting {
    pub stamp: Stamp,
    pub value: Value,
}

/// A copy without anything that only means something on this device. Local files do not travel.
pub fn portable(track: &Track) -> Option<Track> {
    if !matches!(track.source, TrackRef::Stream { .. }) {
        return None;
    }
    let mut clean = track.clone();
    clean.cover_key = None;
    clean.cover_url = clean.cover_url.filter(|url| url.starts_with("https://"));
    Some(clean)
}

fn play_key(at: i64, track: &Track) -> String {
    format!("{at:013}:{}", track.id)
}

impl List {
    /// The songs that are still there, in the agreed order; newcomers go last.
    pub fn live(&self) -> Vec<&Track> {
        let alive = |id: &String| self.items.get(id).filter(|i| !i.removed);
        let mut ids: Vec<&String> = self.order.iter().filter(|id| alive(id).is_some()).collect();
        let mut rest: Vec<(&i64, &String)> = self
            .items
            .iter()
            .filter(|(id, item)| !item.removed && !self.order.contains(id))
            .map(|(id, item)| (&item.stamp.at, id))
            .collect();
        rest.sort();
        ids.extend(rest.into_iter().map(|(_, id)| id));
        ids.into_iter()
            .filter_map(|id| alive(id)?.track.as_ref())
            .collect()
    }

    /// Nothing else is kept of it, so every device ends up with the same.
    pub fn delete(&mut self) {
        *self = List {
            deleted: true,
            ..List::default()
        };
    }

    pub(super) fn merge(&mut self, uid: &str, other: &List) -> Vec<Conflict> {
        let mut found = Vec::new();
        if self.deleted || other.deleted {
            self.delete();
            return found;
        }
        self.source = [self.source.take(), other.source.clone()]
            .into_iter()
            .flatten()
            .min();
        let was = Choice::of(self.name.as_str(), &self.named);
        if settle(
            (&mut self.name, &mut self.named),
            (&other.name, &other.named),
        ) {
            let theirs = Choice::of(other.name.as_str(), &other.named);
            found.push(Conflict::new(Kind::Name, uid, "", was, theirs));
        }
        if (other.ordered_at, &other.order) > (self.ordered_at, &self.order) {
            self.order.clone_from(&other.order);
            self.ordered_at = other.ordered_at;
        }
        for (id, theirs) in &other.items {
            let Some(mine) = self.items.get_mut(id) else {
                self.items.insert(id.clone(), theirs.clone());
                continue;
            };
            let was = Choice::of(!mine.removed, &mine.stamp);
            if (theirs.stamp.at, &theirs.stamp.by) > (mine.stamp.at, &mine.stamp.by)
                && theirs.track.is_some()
            {
                mine.track.clone_from(&theirs.track);
            }
            if settle(
                (&mut mine.removed, &mut mine.stamp),
                (&theirs.removed, &theirs.stamp),
            ) {
                let theirs = Choice::of(!theirs.removed, &theirs.stamp);
                found.push(Conflict::new(Kind::Song, uid, id, was, theirs));
            }
        }
        found
    }
}

impl Shared {
    pub fn add_play(&mut self, at: i64, track: Track) {
        self.plays.insert(play_key(at, &track), Play { at, track });
    }

    pub fn add_skip(&mut self, at: i64, track: Track) {
        self.skips.insert(play_key(at, &track), Play { at, track });
    }

    /// Drops what was cleared and the oldest over the limits.
    pub fn trim(&mut self) {
        for (plays, keep) in [(&mut self.plays, PLAYS), (&mut self.skips, SKIPS)] {
            plays.retain(|_, play| play.at > self.cleared_at);
            while plays.len() > keep {
                plays.pop_first();
            }
        }
    }

    /// The stamp of what a clash is about.
    pub fn stamp_of(&self, conflict: &Conflict) -> Option<&Stamp> {
        let list = self.lists.get(&conflict.list).filter(|l| !l.deleted);
        match conflict.kind {
            Kind::Name => list.map(|l| &l.named),
            Kind::Song => list?.items.get(&conflict.id).map(|i| &i.stamp),
            Kind::Setting => self.settings.get(&conflict.id).map(|s| &s.stamp),
        }
    }

    /// Puts the chosen value as a change made now.
    pub fn set(&mut self, conflict: &Conflict, value: &Value, by: &str, at: i64) {
        let list = self.lists.get_mut(&conflict.list);
        match conflict.kind {
            Kind::Name => {
                if let (Some(list), Some(name)) = (list, value.as_str()) {
                    name.clone_into(&mut list.name);
                    list.named.touch(by, at);
                }
            }
            Kind::Song => {
                if let Some(item) = list.and_then(|l| l.items.get_mut(&conflict.id)) {
                    item.removed = value.as_bool() == Some(false);
                    item.stamp.touch(by, at);
                }
            }
            Kind::Setting => {
                if let Some(setting) = self.settings.get_mut(&conflict.id) {
                    setting.value.clone_from(value);
                    setting.stamp.touch(by, at);
                }
            }
        }
    }

    /// Adds what the other copy has. What both changed without seeing each other is returned.
    pub fn merge(&mut self, other: &Shared) -> Vec<Conflict> {
        let mut found = Vec::new();
        self.merge_lists(other, &mut found);
        if self.family.is_empty() || (!other.family.is_empty() && other.family < self.family) {
            self.family.clone_from(&other.family);
        }
        for (id, name) in &other.devices {
            let mine = self.devices.entry(id.clone()).or_default();
            if *name > *mine {
                mine.clone_from(name);
            }
        }
        self.cleared_at = self.cleared_at.max(other.cleared_at);
        for (mine, theirs) in [
            (&mut self.plays, &other.plays),
            (&mut self.skips, &other.skips),
        ] {
            mine.extend(theirs.iter().map(|(k, v)| (k.clone(), v.clone())));
        }
        self.trim();
        for (key, theirs) in &other.settings {
            let Some(mine) = self.settings.get_mut(key) else {
                self.settings.insert(key.clone(), theirs.clone());
                continue;
            };
            let was = Choice::of(mine.value.clone(), &mine.stamp);
            let (mut text, other) = (mine.value.to_string(), theirs.value.to_string());
            let clash = settle((&mut text, &mut mine.stamp), (&other, &theirs.stamp));
            if text == other {
                mine.value.clone_from(&theirs.value);
            }
            if clash {
                let theirs = Choice::of(theirs.value.clone(), &theirs.stamp);
                found.push(Conflict::new(Kind::Setting, "", key, was, theirs));
            }
        }
        found
    }
}

#[cfg(test)]
#[path = "state_tests.rs"]
pub(crate) mod tests;
