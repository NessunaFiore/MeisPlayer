//! Decides when to sync: on opening, on pausing and when something changed. Never just because
//! time passed, and never more than the daily allowance.

use rusqlite::{Connection, OptionalExtension};

use super::local::{load, save, SETTINGS};
use crate::error::AppResult;

const SECOND: i64 = 1_000;
const MINUTE: i64 = 60 * SECOND;
pub const DAY: i64 = 24 * 60 * MINUTE;

/// Several changes in a row travel together.
const QUIET: i64 = 5 * SECOND;
const PAUSED: i64 = 3 * SECOND;
/// Time between two syncs, by what asks for the second one.
/// After a change it starts short, so that closing right away loses nothing, and doubles while
/// the changes do not stop.
const AFTER_CHANGE: i64 = 15 * SECOND;
const AT_MOST: i64 = 5 * MINUTE;
const AFTER_PAUSE: i64 = 5 * MINUTE;
const AFTER_OPEN: i64 = 5 * MINUTE;
const AFTER_START: i64 = 15 * SECOND;

/// Requests in a day, and how many more when the user asks or the app closes.
pub const DAILY: u32 = 30;
pub const EXTRA: u32 = 30;

#[derive(Default)]
pub struct Watch {
    lists: Option<String>,
    playing: bool,
    changed: Option<i64>,
    paused: Option<i64>,
    last: Option<i64>,
    /// How many times in a row the wait doubled.
    streak: u32,
}

impl Watch {
    fn rested(&self, gap: i64) -> i64 {
        self.last.map_or(i64::MIN, |last| last + gap)
    }

    fn gap(&self) -> i64 {
        (AFTER_CHANGE << self.streak).min(AT_MOST)
    }

    /// `lists` is the fingerprint of what is synced here. Returns whether it is time.
    pub fn look(&mut self, now: i64, lists: &str, playing: bool) -> bool {
        match &self.lists {
            Some(known) if known != lists => {
                self.changed = Some((now + QUIET).max(self.rested(self.gap())));
                self.lists = Some(lists.to_owned());
            }
            Some(_) => {}
            None => self.lists = Some(lists.to_owned()),
        }
        if playing {
            self.paused = None;
        } else if self.playing {
            self.paused = Some((now + PAUSED).max(self.rested(AFTER_PAUSE)));
        }
        self.playing = playing;
        [self.changed, self.paused]
            .into_iter()
            .flatten()
            .any(|due| due <= now)
    }

    /// The window is in front again: something may have changed elsewhere.
    pub fn opened(&self, now: i64) -> bool {
        // Starting the app has its own sync.
        self.last.is_some() && self.rested(AFTER_OPEN) <= now
    }

    /// The app starts: the others may have left something while it was closed.
    pub fn started(&self, now: i64) -> bool {
        self.rested(AFTER_START) <= now
    }

    /// What a sync just left here is not a change of the user.
    pub fn done(&mut self, now: i64, lists: String) {
        self.streak = match self.last {
            Some(last) if now - last < 2 * self.gap() => (self.streak + 1).min(5),
            _ => 0,
        };
        self.lists = Some(lists);
        self.last = Some(now);
        self.changed = None;
        self.paused = None;
    }
}

impl Watch {
    /// The app starts: what the last sync left, possibly before it was closed.
    pub fn restore(&mut self, last: i64, lists: String) {
        if last > 0 && self.last.is_none() {
            self.last = Some(last);
            self.lists = Some(lists);
        }
    }

    /// Without waiting: others need what is here.
    pub fn soon(&mut self, now: i64) {
        self.changed = Some(now);
    }

    /// `missed`: something changed here while the sync was on its way. It goes in the next one.
    pub fn merged(&mut self, now: i64, lists: String, missed: bool) {
        self.done(now, lists);
        self.changed = missed.then_some(now + self.gap());
    }
}

/// Lists and synced settings in a few bytes, without reading the songs.
pub fn fingerprint(db: &mut Connection) -> AppResult<String> {
    let mut hash = ring::digest::Context::new(&ring::digest::SHA256);
    for sql in [
        "SELECT id || ':' || name FROM playlists ORDER BY id",
        "SELECT playlist_id || ':' || track_id FROM playlist_items ORDER BY playlist_id, pos",
    ] {
        let mut statement = db.prepare(sql)?;
        let mut rows = statement.query([])?;
        while let Some(row) = rows.next()? {
            hash.update(row.get_ref(0)?.as_str().unwrap_or_default().as_bytes());
            hash.update(b"\n");
        }
    }
    for key in SETTINGS {
        let value: Option<String> = db
            .query_row("SELECT value FROM settings WHERE key = ?1", [key], |r| {
                r.get(0)
            })
            .optional()?;
        hash.update(value.unwrap_or_default().as_bytes());
        hash.update(b"\n");
    }
    Ok(super::keys::hex(&hash.finish().as_ref()[..8]))
}

/// Counts one request. False when today's allowance is used up.
pub fn spend(db: &mut Connection, now: i64, asked: bool) -> AppResult<bool> {
    let mut local = load(db)?;
    if now < local.rest {
        return Ok(false);
    }
    let day = now.div_euclid(DAY);
    let used = if local.spent.0 == day {
        local.spent.1
    } else {
        0
    };
    let limit = if asked { DAILY + EXTRA } else { DAILY };
    if used >= limit {
        return Ok(false);
    }
    local.spent = (day, used + 1);
    save(db, &local)?;
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::sync::local::tests::database;

    #[test]
    fn nothing_happening_never_asks_the_server() {
        let mut watch = Watch::default();
        watch.done(0, "a".to_owned());
        for playing in [false, true] {
            let mut all_day = (0..DAY / SECOND).step_by(3);
            assert!(!all_day.any(|s| watch.look(s * SECOND, "a", playing)));
        }
    }

    #[test]
    fn several_changes_travel_together() {
        let mut watch = Watch::default();
        watch.done(0, "a".to_owned());
        let start = 10 * MINUTE;
        assert!(!watch.look(start, "b", false));
        assert!(!watch.look(start + 6 * SECOND, "c", false));
        assert!(!watch.look(start + 9 * SECOND, "c", false));
        assert!(watch.look(start + 12 * SECOND, "c", false));
        watch.done(start + 12 * SECOND, "c".to_owned());
        // The next one right away waits for its turn.
        assert!(!watch.look(start + 15 * SECOND, "d", false));
        assert!(!watch.look(start + 24 * SECOND, "d", false));
        assert!(watch.look(start + 27 * SECOND, "d", false));
    }

    #[test]
    fn changing_things_without_stopping_waits_more_each_time() {
        let mut watch = Watch::default();
        let mut syncs = 0;
        // Half an hour adding a song every nine seconds.
        for s in (0..30 * 60).step_by(3) {
            let lists = (s / 9).to_string();
            if watch.look(s * SECOND, &lists, false) {
                watch.done(s * SECOND, lists);
                syncs += 1;
            }
        }
        assert!((5..=11).contains(&syncs), "{syncs}");
        // Something on its own, later, goes at once.
        let later = 60 * MINUTE;
        watch.look(later, "x", false);
        assert!(watch.look(later + 6 * SECOND, "x", false));
    }

    #[test]
    fn starting_always_asks_unless_it_was_seconds_ago() {
        let mut watch = Watch::default();
        assert!(watch.started(0));
        watch.restore(10 * MINUTE, String::new());
        assert!(!watch.started(10 * MINUTE + 5 * SECOND));
        assert!(watch.started(10 * MINUTE + 20 * SECOND));
    }

    #[test]
    fn pausing_syncs_soon_but_not_every_time() {
        let mut watch = Watch::default();
        watch.done(0, "a".to_owned());
        let start = 20 * MINUTE;
        watch.look(start, "a", true);
        assert!(!watch.look(start + SECOND, "a", false));
        // Playing again: it was not leaving.
        assert!(!watch.look(start + 2 * SECOND, "a", true));
        assert!(!watch.look(start + 9 * SECOND, "a", true));
        watch.look(start + 10 * SECOND, "a", false);
        assert!(watch.look(start + 13 * SECOND, "a", false));
        watch.done(start + 13 * SECOND, "a".to_owned());
        watch.look(start + 20 * SECOND, "a", true);
        watch.look(start + 30 * SECOND, "a", false);
        assert!(!watch.look(start + 4 * MINUTE, "a", false));
        assert!(watch.look(start + 6 * MINUTE, "a", false));
    }

    #[test]
    fn coming_back_to_the_window_asks_at_most_every_five_minutes() {
        let mut watch = Watch::default();
        assert!(!watch.opened(0), "starting is not coming back");
        watch.done(0, String::new());
        assert!(!watch.opened(4 * MINUTE));
        assert!(watch.opened(5 * MINUTE));
    }

    #[test]
    fn the_allowance_is_per_day_and_leaves_some_for_the_user() {
        let mut db = database();
        for _ in 0..DAILY {
            assert!(spend(&mut db, 5, false).expect("spend"));
        }
        assert!(!spend(&mut db, 6, false).expect("spend"));
        for _ in 0..EXTRA {
            assert!(spend(&mut db, 7, true).expect("spend"));
        }
        assert!(!spend(&mut db, 8, true).expect("spend"));
        assert!(spend(&mut db, DAY, false).expect("spend"));
    }
}
