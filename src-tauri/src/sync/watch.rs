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
const PAUSED: i64 = 2 * SECOND;
/// Time between two syncs, by what asks for the second one.
/// After a change it starts short, so that closing right away loses nothing, and doubles while
/// the changes do not stop.
const AFTER_CHANGE: i64 = 15 * SECOND;
const AT_MOST: i64 = 5 * MINUTE;
const TRIES: u32 = 6;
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
    failing: bool,
    /// Requests made today.
    pub spent: u32,
}

impl Watch {
    fn rested(&self, gap: i64) -> i64 {
        self.last.map_or(i64::MIN, |last| last + gap)
    }

    /// Pausing is often leaving: at once, unless the day has already had many.
    fn after_pause(&self) -> i64 {
        match self.spent {
            0..=11 => AFTER_CHANGE,
            12..=19 => 2 * MINUTE,
            _ => AT_MOST,
        }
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
            self.paused = Some((now + PAUSED).max(self.rested(self.after_pause())));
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
    pub fn restore(&mut self, last: i64, now: i64, lists: String) {
        if last > 0 && self.last.is_none() {
            // A clock set back must not stop it for hours.
            self.last = Some(last.min(now));
            self.lists = Some(lists);
        }
    }

    /// It did not get there: a few more tries, each one later than the last.
    pub fn failed(&mut self, now: i64, lists: String) {
        let tries = if self.failing { self.streak + 1 } else { 0 };
        self.done(now, lists);
        self.failing = true;
        self.streak = tries.min(TRIES);
        self.changed = (tries < TRIES).then(|| now + self.gap());
    }

    /// Without waiting: others need what is here.
    pub fn soon(&mut self, now: i64) {
        self.changed = Some(now);
    }

    /// `missed`: something changed here while the sync was on its way. It goes in the next one.
    pub fn merged(&mut self, now: i64, lists: String, missed: bool, spent: u32) {
        self.spent = spent;
        self.done(now, lists);
        if std::mem::take(&mut self.failing) {
            self.streak = 0;
        }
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

/// Whether nothing else goes by itself today.
pub fn used_up(db: &mut Connection) -> AppResult<bool> {
    let (day, used) = load(db)?.spent;
    Ok(day == super::engine::now_ms().div_euclid(DAY) && used >= DAILY)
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
#[path = "watch_tests.rs"]
mod tests;
