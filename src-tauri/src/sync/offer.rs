//! Which "continue where you left off" to show, and remembering the answer.

use rusqlite::Connection;

use super::local::{load, save};
use super::state::Resume;
use crate::error::AppResult;

/// Answered offers remembered.
const REMEMBERED: usize = 20;

/// One listen on one device: it keeps its key while the same song goes on there.
pub fn key(device: &str, resume: &Resume) -> String {
    let song = resume.tracks.first().map_or("", |t| t.id.as_str());
    format!("{device}|{song}|{}", resume.since)
}

/// The latest thing played elsewhere, if newer than here and than what was already answered.
pub fn offer(db: &mut Connection) -> AppResult<Option<(String, Resume)>> {
    let local = load(db)?;
    let own = local.shared.resume.as_ref().map_or(0, |r| r.at);
    let after = own.max(local.answered_at);
    // Drop what was answered before picking the latest, or it would hide the rest.
    Ok(local
        .peers
        .values()
        .filter_map(|r| Some((&r.name, r.resume.as_ref()?)))
        .filter(|(device, resume)| {
            resume.at > after && !local.answered.contains(&key(device, resume))
        })
        .max_by_key(|(_, resume)| resume.at)
        .map(|(device, resume)| (device.clone(), resume.clone())))
}

/// `at` comes from the other device's clock: never let it run past `now` here, or a fast one
/// would hide everything played later on the rest.
pub fn dismiss(db: &mut Connection, shown: &str, at: i64, now: i64) -> AppResult<()> {
    let mut local = load(db)?;
    local.answered.retain(|k| k != shown);
    local.answered.push(shown.to_owned());
    let extra = local.answered.len().saturating_sub(REMEMBERED);
    local.answered.drain(..extra);
    local.answered_at = local.answered_at.max(at.min(now));
    save(db, &local)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::sync::local::Peer;
    use crate::sync::state::tests::song;

    fn played(device: &str, id: &str, at: i64, since: i64) -> Peer {
        let resume = Resume {
            tracks: vec![song(id)],
            position_ms: 0,
            at,
            since,
        };
        Peer {
            rev: 1,
            name: device.to_owned(),
            resume: Some(resume),
        }
    }

    fn title(found: Option<(String, Resume)>) -> Option<String> {
        found.map(|(_, r)| r.tracks[0].title.clone())
    }

    fn among(db: &mut Connection, peers: &[Peer]) -> Option<(String, Resume)> {
        let mut local = load(db).expect("load");
        local.peers = peers.iter().map(|p| (p.name.clone(), p.clone())).collect();
        save(db, &local).expect("save");
        offer(db).expect("offer")
    }

    fn shown(db: &mut Connection, peers: &[Peer]) -> Option<String> {
        title(among(db, peers))
    }

    fn database() -> Connection {
        let mut db = Connection::open_in_memory().expect("memory");
        crate::db::migrate(&mut db).expect("migrate");
        db
    }

    fn answer(db: &mut Connection, peers: &[Peer]) {
        let (device, resume) = among(db, peers).expect("shown");
        dismiss(db, &key(&device, &resume), resume.at, 1_000).expect("dismiss");
    }

    #[test]
    fn not_now_holds_while_the_same_song_keeps_playing_there() {
        let mut db = database();
        answer(&mut db, &[played("phone", "one", 10, 10)]);
        assert_eq!(shown(&mut db, &[played("phone", "one", 20, 10)]), None);
        let two = shown(&mut db, &[played("phone", "two", 30, 30)]);
        assert_eq!(two, Some("two".to_owned()));
        // Back to the first one: a new listen, even if this device never saw the other.
        let again = shown(&mut db, &[played("phone", "one", 40, 40)]);
        assert_eq!(again, Some("one".to_owned()));
    }

    #[test]
    fn a_device_with_a_fast_clock_does_not_hide_the_others() {
        let mut db = database();
        answer(&mut db, &[played("fast", "one", 90_000, 1)]);
        let fast = played("fast", "one", 90_000, 1);
        let later = shown(&mut db, &[fast, played("phone", "two", 2_000, 2_000)]);
        assert_eq!(later, Some("two".to_owned()));
    }

    #[test]
    fn a_device_that_leaves_does_not_bring_back_older_offers() {
        let mut db = database();
        let both = [played("old", "a", 5, 5), played("phone", "one", 10, 10)];
        answer(&mut db, &both);
        assert_eq!(shown(&mut db, &both[..1]), None);
        assert_eq!(shown(&mut db, &both), None);
    }
}
