//! Cambios de cola que piden los invitados de una party. Solo tocan lo que aún no suena.

use super::{Controller, Effect};
use crate::model::Track;

/// Canciones que puede haber esperando.
const LIMIT: usize = 200;

/// Motivo que la página de los invitados sabe explicar.
#[derive(Debug, PartialEq, Eq, Clone, Copy)]
pub enum Refusal {
    Duplicated,
    Full,
    Shuffled,
    Missing,
}

type Change<T> = (Result<T, Refusal>, Vec<Effect>);

impl Controller {
    /// La añade detrás de las que ya pidieron los invitados y delante del resto. Devuelve su id.
    pub fn guest_add(&mut self, track: Track, theirs: impl Fn(&str) -> bool) -> Change<String> {
        let snapshot = self.playlist.snapshot(0);
        let current = snapshot.current_item_id.as_deref();
        let waits = |id: &str| snapshot.upcoming_ids.iter().any(|u| u == id);
        let queued = |id: &str| (Some(id) == current && !self.finished) || waits(id);
        if snapshot
            .items
            .iter()
            .any(|i| i.track.id == track.id && queued(&i.item_id))
        {
            return (Err(Refusal::Duplicated), vec![]);
        }
        if snapshot.upcoming_ids.len() >= LIMIT {
            return (Err(Refusal::Full), vec![]);
        }
        let place = snapshot
            .items
            .iter()
            .rposition(|i| waits(&i.item_id) && theirs(&i.item_id))
            .or_else(|| {
                snapshot
                    .items
                    .iter()
                    .position(|i| Some(i.item_id.as_str()) == current)
            })
            .map_or(0, |index| index + 1);
        let (resume, empty) = (self.finished, current.is_none());
        let mut added = String::new();
        let mut effects = self.edit(|queue| {
            queue.add(vec![track]);
            added = queue.queue().ids().pop().unwrap_or_default();
            queue.move_item(&added, place);
        });
        if resume {
            effects.extend(self.next());
        } else if empty {
            effects.extend(self.play());
        }
        (Ok(added), effects)
    }

    /// La pone justo antes de `before`, o al final.
    pub fn guest_move(&mut self, id: &str, before: Option<&str>) -> Change<()> {
        if self.playlist.shuffle() {
            return (Err(Refusal::Shuffled), vec![]);
        }
        let upcoming = self.playlist.snapshot(0).upcoming_ids;
        let waits = |id: &str| upcoming.iter().any(|u| u == id);
        if !waits(id) || before.is_some_and(|b| b == id || !waits(b)) {
            return (Err(Refusal::Missing), vec![]);
        }
        let rest: Vec<String> = self.playlist.queue().ids();
        let to = rest
            .iter()
            .filter(|other| *other != id)
            .position(|other| Some(other.as_str()) == before)
            .unwrap_or(rest.len());
        (
            Ok(()),
            self.edit(|queue| {
                queue.move_item(id, to);
            }),
        )
    }

    pub fn guest_remove(&mut self, id: &str) -> Change<()> {
        if !self
            .playlist
            .snapshot(0)
            .upcoming_ids
            .iter()
            .any(|u| u == id)
        {
            return (Err(Refusal::Missing), vec![]);
        }
        (
            Ok(()),
            self.edit(|queue| {
                queue.remove(id);
            }),
        )
    }
}

#[cfg(test)]
mod tests {
    use super::super::PlayQueue;
    use super::*;
    use crate::model::{PlayerStatus, TrackRef};

    fn track(n: u32) -> Track {
        Track {
            id: format!("ytmusic:{n}"),
            source: TrackRef::Stream {
                video_id: n.to_string(),
            },
            title: n.to_string(),
            artists: vec![],
            album: None,
            duration_ms: Some(200_000),
            cover_url: None,
            cover_key: None,
        }
    }

    fn playing(count: u32) -> Controller {
        let mut c = Controller::new(PlayQueue::new(fastrand::Rng::with_seed(1)));
        c.replace((0..count).map(track).collect(), 0, true);
        c
    }

    fn titles(c: &Controller) -> String {
        let items = c.playlist.queue().items();
        items.iter().map(|i| i.track.title.as_str()).collect()
    }

    #[test]
    fn guests_songs_go_together_and_before_the_rest() {
        let mut c = playing(3);
        let first = c.guest_add(track(7), |_| false).0.expect("primera");
        let second = c.guest_add(track(8), |id| id == first).0.expect("segunda");
        assert_eq!(titles(&c), "07812");
        assert_ne!(first, second);
        assert_eq!(c.guest_add(track(8), |_| false).0, Err(Refusal::Duplicated));
        assert_eq!(c.guest_add(track(0), |_| false).0, Err(Refusal::Duplicated));
    }

    #[test]
    fn adding_wakes_an_empty_or_finished_queue() {
        let mut c = Controller::new(PlayQueue::new(fastrand::Rng::with_seed(1)));
        c.guest_add(track(1), |_| false).0.expect("primera");
        assert_eq!(c.state().status, PlayerStatus::Loading);
        c.ended(c.generation);
        c.guest_add(track(2), |_| false).0.expect("segunda");
        assert_eq!(c.state().item.expect("actual").track.title, "2");
        assert_eq!(c.state().status, PlayerStatus::Loading);
    }

    #[test]
    fn moves_and_removes_only_what_waits() {
        let mut c = playing(4);
        assert_eq!(c.guest_move("q4", Some("q2")).0, Ok(()));
        assert_eq!(titles(&c), "0312");
        assert_eq!(c.guest_move("q4", None).0, Ok(()));
        assert_eq!(titles(&c), "0123");
        assert_eq!(c.guest_move("q1", None).0, Err(Refusal::Missing));
        assert_eq!(c.guest_move("q2", Some("q1")).0, Err(Refusal::Missing));
        assert_eq!(c.guest_remove("q1").0, Err(Refusal::Missing));
        assert_eq!(c.guest_remove("q3").0, Ok(()));
        assert_eq!(titles(&c), "013");
        c.playlist.set_shuffle(true);
        assert_eq!(c.guest_move("q2", None).0, Err(Refusal::Shuffled));
    }
}
