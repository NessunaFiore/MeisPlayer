//! Who changed a value and how many times: tells a newer value from a clash without trusting clocks.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Stamp {
    /// Milliseconds since 1970. Always later than the change it follows, whatever the clock says.
    pub at: i64,
    /// Changes made by each device.
    pub v: BTreeMap<String, u64>,
    /// Who made the last one.
    pub by: String,
}

impl Stamp {
    pub fn new(by: &str, at: i64) -> Self {
        let mut stamp = Self::default();
        stamp.touch(by, at);
        stamp
    }

    pub fn touch(&mut self, by: &str, at: i64) {
        self.at = at.max(self.at + 1);
        *self.v.entry(by.to_owned()).or_default() += 1;
        by.clone_into(&mut self.by);
    }

    /// Knows every change the other one has.
    fn includes(&self, other: &Self) -> bool {
        let count = |device: &String| self.v.get(device).copied().unwrap_or(0);
        other.v.iter().all(|(device, n)| count(device) >= *n)
    }

    /// Each side has a change the other did not see.
    pub fn clashes(&self, other: &Self) -> bool {
        !self.includes(other) && !other.includes(self)
    }

    /// The result of joining both knows the changes of both.
    fn absorb(&mut self, other: &Self) {
        for (device, n) in &other.v {
            let mine = self.v.entry(device.clone()).or_default();
            *mine = (*mine).max(*n);
        }
    }
}

/// Keeps the latest of two values. A change always has a later date than the one it follows, so
/// the order of merging does not matter; equal dates are settled by the value.
/// Returns whether they were different and neither knew the other.
pub fn settle<T: Clone + PartialEq + Ord>(
    mine: (&mut T, &mut Stamp),
    theirs: (&T, &Stamp),
) -> bool {
    let clash = mine.0 != theirs.0 && mine.1.clashes(theirs.1);
    if (theirs.1.at, theirs.0, &theirs.1.by) > (mine.1.at, mine.0, &mine.1.by) {
        mine.0.clone_from(theirs.0);
        mine.1.at = theirs.1.at;
        mine.1.by.clone_from(&theirs.1.by);
    }
    mine.1.absorb(theirs.1);
    clash
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum Kind {
    /// The name of a list.
    Name,
    /// A song of a list: there or removed.
    Song,
    Setting,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Choice {
    pub value: Value,
    pub at: i64,
    pub by: String,
}

impl Choice {
    pub fn of(value: impl Into<Value>, stamp: &Stamp) -> Self {
        Self {
            value: value.into(),
            at: stamp.at,
            by: stamp.by.clone(),
        }
    }
}

/// Two devices changed the same thing without having seen each other.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Conflict {
    pub kind: Kind,
    /// Empty for a setting.
    pub list: String,
    /// Song or setting; empty for a name.
    pub id: String,
    /// The latest, which is already in use, and the other one.
    pub options: [Choice; 2],
}

impl Conflict {
    pub fn new(kind: Kind, list: &str, id: &str, one: Choice, other: Choice) -> Self {
        let first = (one.at, one.value.to_string()) >= (other.at, other.value.to_string());
        Self {
            kind,
            list: list.to_owned(),
            id: id.to_owned(),
            options: if first { [one, other] } else { [other, one] },
        }
    }

    pub fn key(&self) -> String {
        let kind = self.kind as u8;
        format!("{kind}|{}|{}|{}", self.list, self.id, self.options[0].at)
    }

    pub fn same_place(&self, other: &Self) -> bool {
        (self.kind, &self.list, &self.id) == (other.kind, &other.list, &other.id)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// (value, stamp) after both orders of merging, and whether they clashed.
    fn join(a: &(i32, Stamp), b: &(i32, Stamp)) -> ((i32, Stamp), bool) {
        let (mut ab, mut ba) = (a.clone(), b.clone());
        let clash = settle((&mut ab.0, &mut ab.1), (&b.0, &b.1));
        assert_eq!(clash, settle((&mut ba.0, &mut ba.1), (&a.0, &a.1)));
        assert_eq!(ab, ba, "the order does not matter");
        (ab, clash)
    }

    fn then(from: &(i32, Stamp), value: i32, by: &str, at: i64) -> (i32, Stamp) {
        let mut stamp = from.1.clone();
        stamp.touch(by, at);
        (value, stamp)
    }

    #[test]
    fn a_change_made_knowing_the_other_wins_even_with_a_slow_clock() {
        let first = (1, Stamp::new("pc", 9_000));
        let after = then(&first, 2, "phone", 50);
        assert_eq!(join(&first, &after), (after.clone(), false));
    }

    #[test]
    fn changes_that_did_not_see_each_other_clash_and_the_latest_stays() {
        let base = (1, Stamp::new("pc", 100));
        // More changes on one side do not make it newer.
        let pc = then(&then(&base, 2, "pc", 200), 3, "pc", 300);
        let phone = then(&base, 4, "phone", 900);
        let (merged, clash) = join(&pc, &phone);
        assert!(clash);
        assert_eq!(merged.0, 4);
        // Once joined, neither old copy clashes again.
        assert_eq!(join(&merged, &pc), (merged.clone(), false));
        assert_eq!(join(&merged, &phone), (merged.clone(), false));
    }

    #[test]
    fn the_same_change_on_both_sides_is_not_a_clash() {
        let (one, two) = ((7, Stamp::new("pc", 1)), (7, Stamp::new("phone", 2)));
        assert!(!join(&one, &two).1);
    }

    #[test]
    fn three_copies_end_the_same_in_any_order() {
        let base = (0, Stamp::new("a", 10));
        let copies = [
            then(&base, 1, "a", 500),
            then(&base, 2, "b", 700),
            then(&then(&base, 3, "c", 20), 4, "c", 30),
        ];
        let all = |order: [usize; 3]| {
            let first = join(&copies[order[0]], &copies[order[1]]).0;
            join(&first, &copies[order[2]]).0
        };
        let expected = all([0, 1, 2]);
        for order in [[0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]] {
            assert_eq!(all(order), expected);
        }
        assert_eq!(expected.0, 2);
    }
}
