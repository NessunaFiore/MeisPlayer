//! La cola no se corta: al sonar la última canción se añaden otras parecidas.

use std::collections::HashSet;

use super::{Controller, Effect};
use crate::model::{RepeatMode, Track};

/// Canciones que se añaden cada vez.
const BATCH: usize = 30;

impl Controller {
    pub(super) fn is_last(&self) -> bool {
        self.playlist.repeat() == RepeatMode::Off && self.playlist.peek_next().is_none()
    }

    /// Añade `found` si `item_id` sigue siendo la última. Si ya había terminado, continúa.
    pub fn extend(&mut self, item_id: &str, found: Vec<Track>) -> Vec<Effect> {
        if self.playlist.queue().current_id() != Some(item_id) || !self.is_last() {
            return vec![];
        }
        let tracks = self.unheard(found);
        if tracks.is_empty() {
            return vec![];
        }
        let resume = self.finished;
        let mut effects = self.edit(|queue| queue.add(tracks));
        if resume {
            effects.extend(self.next());
        }
        effects
    }

    /// Las que no están en la cola; si ya sonaron todas, se repiten salvo la actual.
    fn unheard(&self, found: Vec<Track>) -> Vec<Track> {
        let queue = self.playlist.queue();
        let queued: HashSet<&str> = queue.items().iter().map(|i| i.track.id.as_str()).collect();
        let current = queue.current().map(|item| item.track.id.as_str());
        let mut seen = HashSet::new();
        let (fresh, repeated): (Vec<Track>, Vec<Track>) = found
            .into_iter()
            .filter(|t| Some(t.id.as_str()) != current && seen.insert(t.id.clone()))
            .partition(|t| !queued.contains(t.id.as_str()));
        let mut tracks = if fresh.is_empty() { repeated } else { fresh };
        tracks.truncate(BATCH);
        tracks
    }
}

#[cfg(test)]
mod tests {
    use super::super::PlayQueue;
    use super::*;
    use crate::model::{PlayerStatus, TrackRef};

    fn tracks(range: std::ops::Range<u32>) -> Vec<Track> {
        range
            .map(|n| Track {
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
            })
            .collect()
    }

    fn playing(count: u32) -> Controller {
        let mut c = Controller::new(PlayQueue::new(fastrand::Rng::with_seed(1)));
        c.replace(tracks(0..count), 0, true);
        c
    }

    fn asks(c: &mut Controller) -> bool {
        c.report(c.generation, PlayerStatus::Playing, 100, None)
            .iter()
            .any(|e| matches!(e, Effect::Extend(_)))
    }

    fn current(c: &Controller) -> (String, String) {
        let item = c.state().item.expect("actual");
        (item.item_id, item.track.title)
    }

    #[test]
    fn asks_once_and_only_on_the_last_song() {
        let mut c = playing(2);
        assert!(!asks(&mut c));
        c.next();
        assert!(asks(&mut c));
        assert!(!asks(&mut c));
        c.playlist.set_repeat(RepeatMode::All);
        c.jump("q2");
        assert!(!asks(&mut c));
    }

    #[test]
    fn adds_thirty_new_songs_without_cutting_the_current_one() {
        let mut c = playing(1);
        let generation = c.generation;
        c.extend("q1", tracks(0..50));
        assert_eq!(c.generation, generation);
        assert_eq!(c.playlist.queue().items().len(), 31);
        assert_eq!(c.playlist.queue().items()[1].track.title, "1");
        // Ya no es la última: una respuesta tardía no añade nada.
        assert!(c.extend("q1", tracks(60..70)).is_empty());
        assert!(c.extend("otra", tracks(60..70)).is_empty());
    }

    #[test]
    fn continues_if_the_song_had_already_ended() {
        let mut c = playing(1);
        c.ended(c.generation);
        assert_eq!(c.state().status, PlayerStatus::Paused);
        c.extend("q1", tracks(0..3));
        assert_eq!(current(&c).1, "1");
        assert_eq!(c.state().status, PlayerStatus::Loading);
    }

    #[test]
    fn repeats_only_when_nothing_is_new() {
        let mut c = playing(3);
        c.jump("q3");
        c.extend("q3", tracks(0..3));
        let titles: Vec<_> = c.playlist.queue().items()[3..]
            .iter()
            .map(|i| i.track.title.clone())
            .collect();
        assert_eq!(titles, ["0", "1"]);
    }
}
