//! Which list is which. Each one gets its own id where it is made; when two devices turn out to
//! have the same list, by where it came from or by its name, one id takes over the other.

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
        // Deleting the half one device had does not take the other one with it.
        if !moved.deleted {
            list.merge(&keep, &moved);
        }
        let stub = List {
            into: Some(keep),
            ..List::default()
        };
        self.lists.insert(gone, stub);
    }

    pub(super) fn merge_lists(&mut self, other: &Shared, found: &mut Vec<Conflict>) {
        for (uid, list) in other.lists.iter().filter(|(_, l)| l.into.is_none()) {
            let here = self.resolve(uid);
            match self.lists.get_mut(&here) {
                // It does not know yet that they are one: its deletion was about the other half.
                Some(_) if here != *uid && list.deleted => {}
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
    }
}

/// Lists of the other device that are one of this device's, before they have met.
pub fn twins(local: &Local, remote: &Shared) -> Vec<(String, String)> {
    let known: Vec<String> = remote
        .lists
        .keys()
        .map(|uid| local.shared.resolve(uid))
        .collect();
    let mut free: Vec<(&String, &List)> = local
        .shared
        .lists
        .iter()
        .filter(|(uid, l)| *uid != FAVORITES && !l.deleted && l.into.is_none())
        // Someone who has both means two different lists.
        .filter(|(uid, _)| local.ids.contains_key(*uid) && !known.contains(uid))
        .collect();
    let mut found = Vec::new();
    for (uid, list) in &remote.lists {
        if list.deleted || list.into.is_some() || local.shared.lists.contains_key(uid) {
            continue;
        }
        if let Some(at) = free.iter().position(|(_, mine)| same(mine, list)) {
            found.push((uid.clone(), free.remove(at).0.clone()));
        }
    }
    found
}
