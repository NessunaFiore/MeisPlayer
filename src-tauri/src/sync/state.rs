//! What devices share, and how two copies become one.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::model::{Track, TrackRef};

pub const PLAYS: usize = 2000;
pub const SKIPS: usize = 500;

/// Everything one device uploads. Merging is commutative, so any order gives the same result.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct Shared {
    /// Name of the device that wrote this copy.
    pub name: String,
    /// Only the writer's own; never merged.
    pub resume: Option<Resume>,
    pub lists: BTreeMap<String, List>,
    /// Keyed by time and track, so the oldest come first.
    pub plays: BTreeMap<String, Play>,
    pub skips: BTreeMap<String, Play>,
    pub cleared_at: i64,
    pub settings: BTreeMap<String, Setting>,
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
    pub named_at: i64,
    /// A list never comes back: its id is not reused.
    pub deleted: bool,
    pub items: BTreeMap<String, Item>,
    pub order: Vec<String>,
    pub ordered_at: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Item {
    pub at: i64,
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
    pub at: i64,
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
            .map(|(id, item)| (&item.at, id))
            .collect();
        rest.sort();
        ids.extend(rest.into_iter().map(|(_, id)| id));
        ids.into_iter()
            .filter_map(|id| alive(id)?.track.as_ref())
            .collect()
    }

    fn merge(&mut self, other: &List) {
        self.deleted |= other.deleted;
        if (other.named_at, &other.name) > (self.named_at, &self.name) {
            self.name.clone_from(&other.name);
            self.named_at = other.named_at;
        }
        if (other.ordered_at, &other.order) > (self.ordered_at, &self.order) {
            self.order.clone_from(&other.order);
            self.ordered_at = other.ordered_at;
        }
        for (id, theirs) in &other.items {
            let newer = self
                .items
                .get(id)
                .is_none_or(|mine| (theirs.at, theirs.removed) > (mine.at, mine.removed));
            if newer {
                self.items.insert(id.clone(), theirs.clone());
            }
        }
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

    pub fn merge(&mut self, other: &Shared) {
        for (id, list) in &other.lists {
            match self.lists.get_mut(id) {
                Some(mine) => mine.merge(list),
                None => {
                    self.lists.insert(id.clone(), list.clone());
                }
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
            let newer = self.settings.get(key).is_none_or(|mine| {
                (theirs.at, theirs.value.to_string()) > (mine.at, mine.value.to_string())
            });
            if newer {
                self.settings.insert(key.clone(), theirs.clone());
            }
        }
    }
}

#[cfg(test)]
#[path = "state_tests.rs"]
pub(crate) mod tests;
