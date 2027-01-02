//! Which list is which. Each one gets its own id where it is made; when two devices turn out to
//! have the same list, by where it came from or by its name, one id takes over the other.

use std::collections::BTreeMap;

use super::local::{Local, FAVORITES};
use super::stamp::Conflict;
use super::state::{List, Shared};

fn same(a: &List, b: &List) -> bool {
    match (&a.source, &b.source) {
        (Some(a), Some(b)) => a == b,
        _ => a.name.trim().to_lowercase() == b.name.trim().to_lowercase(),
    }
}

impl Shared {
    /// The id that has the songs of `uid` now.
    pub fn resolve(&self, uid: &str) -> String {
        let mut uid = uid.to_owned();
        // Always towards a smaller id, so it ends.
        while let Some(next) = self.lists.get(&uid).and_then(|l| l.into.clone()) {
            if next >= uid {
                break;
            }
            uid = next;
        }
        uid
    }

    /// The user deleted it here: under every name this device knows for it.
    pub fn delete(&mut self, uid: &str) {
        let here = self.resolve(uid);
        let all: Vec<String> = self.lists.keys().cloned().collect();
        let known = all.into_iter().filter(|id| self.resolve(id) == here);
        let ends = known.collect();
        let list = self.lists.entry(here).or_default();
        *list = List {
            deleted: true,
            ends,
            ..List::default()
        };
    }

    /// Two ids for one list: the smaller one stays, on every device.
    pub fn unite(&mut self, one: &str, other: &str) {
        let (one, other) = (self.resolve(one), self.resolve(other));
        if one == other {
            return;
        }
        let (keep, gone) = if one < other {
            (one, other)
        } else {
            (other, one)
        };
        let moved = self.lists.remove(&gone).unwrap_or_default();
        let list = self.lists.entry(keep.clone()).or_default();
        list.merge(&keep, &moved);
        let stub = List {
            into: Some(keep),
            ..List::default()
        };
        self.lists.insert(gone, stub);
    }

    /// Every device must come to the same result, whatever order the copies came in.
    pub fn tidy(&mut self) {
        let mut names: BTreeMap<String, Vec<String>> = BTreeMap::new();
        for uid in self.lists.keys() {
            names
                .entry(self.resolve(uid))
                .or_default()
                .push(uid.clone());
        }
        for (here, ids) in names {
            for uid in ids.iter().filter(|uid| **uid != here) {
                if let Some(stub) = self.lists.get_mut(uid) {
                    stub.into = Some(here.clone());
                }
            }
            let Some(list) = self.lists.get_mut(&here) else {
                continue;
            };
            list.deleted = ids.iter().all(|uid| list.ends.contains(uid));
            if list.deleted {
                *list = List {
                    deleted: true,
                    ends: std::mem::take(&mut list.ends),
                    ..List::default()
                };
            }
        }
    }

    pub(super) fn merge_lists(&mut self, other: &Shared, found: &mut Vec<Conflict>) {
        for (uid, list) in other.lists.iter().filter(|(_, l)| l.into.is_none()) {
            let here = self.resolve(uid);
            match self.lists.get_mut(&here) {
                Some(mine) => found.extend(mine.merge(&here, list)),
                None => {
                    self.lists.insert(here, list.clone());
                }
            }
        }
        for (uid, list) in &other.lists {
            if let Some(into) = &list.into {
                self.unite(uid, into);
            }
        }
        self.tidy();
        found.retain(|c| self.lists.get(&c.list).is_some_and(|l| !l.deleted));
    }
}

/// Lists of the other device that are one of this device's: theirs and mine.
pub fn twins(local: &Local, remote: &Shared) -> Vec<(String, String)> {
    let shared = &local.shared;
    let alive = |of: &'_ Shared, uid: &str| {
        let list = of.lists.get(&of.resolve(uid)).cloned();
        list.filter(|l| !l.deleted)
    };
    let mut free: Vec<(&String, &List)> = shared
        .lists
        .iter()
        .filter(|(uid, l)| *uid != FAVORITES && !l.deleted && l.into.is_none())
        .filter(|(uid, _)| local.ids.contains_key(*uid))
        .collect();
    let mut found = Vec::new();
    for (uid, theirs) in &remote.lists {
        if theirs.deleted || theirs.into.is_some() || uid == FAVORITES {
            continue;
        }
        let here = shared.resolve(uid);
        let known = alive(shared, uid);
        // Deleted here: what has its name now is another one.
        if known.is_none() && shared.lists.contains_key(&here) {
            continue;
        }
        let twin = free.iter().position(|(mine_uid, mine)| {
            let there = alive(remote, mine_uid);
            **mine_uid != here
                && same(mine, theirs)
                // Two that both devices already tell apart are two.
                && !(known.is_some() && there.is_some())
                // So are two with one name on the same device.
                && !known.as_ref().is_some_and(|k| same(k, mine))
                && !there.is_some_and(|t| same(&t, theirs))
        });
        if let Some(at) = twin {
            found.push((uid.clone(), free.remove(at).0.clone()));
        }
    }
    found
}
