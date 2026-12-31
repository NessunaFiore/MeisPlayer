//! La cola no se corta: detrás esperan canciones parecidas, a la vista y sin mezclarse con ella.

use std::collections::HashSet;

use super::transport::Move;
use super::{Controller, Effect};
use crate::model::{QueueItem, RepeatMode, Track};

/// Canciones que se proponen cada vez.
const BATCH: usize = 30;

#[derive(Default)]
pub struct Suggested {
    pub tracks: Vec<Track>,
    /// Elemento de la cola al que se parecen.
    seed: Option<String>,
    /// No había nada nuevo: son canciones que ya están en la cola.
    again: bool,
}

impl Controller {
    /// Faltan, o eran para otra última canción. Al repetir la cola no se usan.
    pub(super) fn wants_suggestions(&self) -> bool {
        let last = self.playlist.last().map(|item| &item.item_id);
        self.playlist.repeat() == RepeatMode::Off
            && last.is_some()
            && (self.suggested.tracks.is_empty() || self.suggested.seed.as_ref() != last)
    }

    /// Propone `found` si `item_id` sigue siendo la última. Si la cola ya había terminado, continúa.
    pub fn suggest(&mut self, item_id: &str, found: Vec<Track>) -> Vec<Effect> {
        if self.playlist.last().map(|item| item.item_id.as_str()) != Some(item_id) {
            return vec![];
        }
        let (tracks, again) = self.unheard(found);
        if tracks.is_empty() {
            return vec![];
        }
        self.suggested = Suggested {
            tracks,
            seed: Some(item_id.to_owned()),
            again,
        };
        if self.finished && self.playlist.repeat() == RepeatMode::Off {
            return self.next();
        }
        self.queue_changed()
    }

    pub fn drop_suggestions(&mut self) -> Vec<Effect> {
        if self.suggested.tracks.is_empty() {
            return vec![];
        }
        self.suggested = Suggested::default();
        self.queue_changed()
    }

    /// Quita una canción de las recomendaciones pendientes antes de que suene.
    pub fn remove_suggestion(&mut self, track_id: &str) -> Vec<Effect> {
        let before = self.suggested.tracks.len();
        self.suggested.tracks.retain(|t| t.id != track_id);
        if self.suggested.tracks.len() == before {
            return vec![];
        }
        self.queue_changed()
    }

    /// Todas pasan a la cola y suena la elegida.
    pub fn play_suggestion(&mut self, track_id: &str) -> Vec<Effect> {
        let tracks = std::mem::take(&mut self.suggested).tracks;
        let Some(at) = tracks.iter().position(|t| t.id == track_id) else {
            return vec![];
        };
        let first = self.playlist.queue().items().len();
        self.playlist.continue_with(tracks);
        let chosen = self.playlist.queue().items().get(first + at);
        let id = chosen.map(|item| item.item_id.clone()).unwrap_or_default();
        self.jump(&id)
    }

    /// Avanza; al acabarse la cola, las propuestas pasan a formar parte de ella.
    pub(super) fn advance(&mut self, auto: bool) -> Move {
        match self.playlist.advance(auto) {
            Move::End if !self.suggested.tracks.is_empty() => {
                let tracks = std::mem::take(&mut self.suggested).tracks;
                self.playlist.continue_with(tracks);
                self.playlist.advance(auto)
            }
            movement => movement,
        }
    }

    /// Lo siguiente que sonará, para adelantarlo.
    pub(super) fn coming(&self) -> Option<QueueItem> {
        if let Some(id) = self.playlist.peek_next() {
            return self.playlist.queue().get(id).cloned();
        }
        let off = self.playlist.repeat() == RepeatMode::Off;
        let track = self.suggested.tracks.first().filter(|_| off)?;
        Some(QueueItem {
            item_id: String::new(),
            track: track.clone(),
        })
    }

    /// Una propuesta que ya se puso en la cola deja de proponerse.
    pub(super) fn review_suggestions(&mut self) {
        let items = self.playlist.queue().items();
        if items.is_empty() {
            self.suggested = Suggested::default();
        } else if !self.suggested.again {
            let queued = |t: &Track| items.iter().any(|item| item.track.id == t.id);
            self.suggested.tracks.retain(|t| !queued(t));
        }
    }

    /// Las que no están en la cola; si ya sonaron todas, se repiten salvo la última.
    fn unheard(&self, found: Vec<Track>) -> (Vec<Track>, bool) {
        let queue = self.playlist.queue();
        let queued: HashSet<&str> = queue.items().iter().map(|i| i.track.id.as_str()).collect();
        let last = self.playlist.last().map(|item| item.track.id.as_str());
        let mut seen = HashSet::new();
        let (fresh, repeated): (Vec<Track>, Vec<Track>) = found
            .into_iter()
            .filter(|t| Some(t.id.as_str()) != last && seen.insert(t.id.clone()))
            .partition(|t| !queued.contains(t.id.as_str()));
        let again = fresh.is_empty();
        let mut tracks = if again { repeated } else { fresh };
        tracks.truncate(BATCH);
        (tracks, again)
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
    fn asks_as_soon_as_the_queue_plays_and_only_once() {
        let mut c = playing(3);
        assert!(asks(&mut c));
        assert!(!asks(&mut c));
        c.suggest("q3", tracks(10..20));
        c.next();
        assert!(!asks(&mut c));
        // Otra última canción pide otras parecidas; mientras llegan, siguen a la vista las de antes.
        c.edit(|queue| queue.add(tracks(50..51)));
        assert!(asks(&mut c));
        assert_eq!(c.snapshot().suggestions.len(), 10);
    }

    #[test]
    fn repeating_the_queue_leaves_suggestions_out() {
        let mut c = playing(2);
        c.playlist.set_repeat(RepeatMode::All);
        assert!(!asks(&mut c));
        c.playlist.set_repeat(RepeatMode::Off);
        c.suggest("q2", tracks(10..20));
        c.playlist.set_repeat(RepeatMode::All);
        c.next();
        c.next();
        assert_eq!(current(&c).0, "q1");
        assert_eq!(c.playlist.queue().items().len(), 2);
    }

    #[test]
    fn they_stay_apart_until_the_queue_ends() {
        let mut c = playing(1);
        let generation = c.generation;
        c.suggest("q1", tracks(0..50));
        assert_eq!(c.generation, generation);
        assert_eq!(c.playlist.queue().items().len(), 1);
        assert_eq!(c.snapshot().suggestions.len(), 30);
        assert_eq!(c.coming().map(|i| i.track.title), Some("1".to_owned()));
        c.ended(c.generation);
        assert_eq!(current(&c).1, "1");
        assert_eq!(c.playlist.queue().items().len(), 31);
        assert!(c.snapshot().suggestions.is_empty());
        assert_eq!(c.snapshot().played_ids, ["q1"]);
        // Una respuesta tardía para la cola anterior no cuenta.
        assert!(c.suggest("q1", tracks(60..70)).is_empty());
    }

    #[test]
    fn keeps_their_order_when_shuffled() {
        let mut c = playing(5);
        c.playlist.set_shuffle(true);
        let last = c.playlist.last().expect("última").item_id.clone();
        c.suggest(&last, tracks(10..14));
        for _ in 0..5 {
            c.next();
        }
        assert_eq!(current(&c).1, "10");
        c.next();
        assert_eq!(current(&c).1, "11");
    }

    #[test]
    fn a_chosen_one_plays_and_the_rest_follow() {
        let mut c = playing(2);
        c.suggest("q2", tracks(10..15));
        c.play_suggestion("ytmusic:12");
        assert_eq!(current(&c).1, "12");
        assert_eq!(c.snapshot().upcoming_ids.len(), 2);
        assert!(c.play_suggestion("otra").is_empty());
    }

    #[test]
    fn queued_or_replaced_they_are_no_longer_suggested() {
        let mut c = playing(2);
        c.suggest("q2", tracks(10..15));
        c.edit(|queue| queue.play_next(tracks(11..12)));
        assert_eq!(c.snapshot().suggestions.len(), 4);
        c.replace(tracks(0..1), 0, true);
        assert!(c.snapshot().suggestions.is_empty());
    }

    #[test]
    fn continues_if_the_song_had_already_ended() {
        let mut c = playing(1);
        c.ended(c.generation);
        assert_eq!(c.state().status, PlayerStatus::Paused);
        c.suggest("q1", tracks(0..3));
        assert_eq!(current(&c).1, "1");
        assert_eq!(c.state().status, PlayerStatus::Loading);
    }

    #[test]
    fn repeats_only_when_nothing_is_new() {
        let mut c = playing(3);
        c.suggest("q3", tracks(0..3));
        let again = c.snapshot().suggestions;
        let titles: Vec<_> = again.iter().map(|t| t.title.as_str()).collect();
        assert_eq!(titles, ["0", "1"]);
    }

    #[test]
    fn removing_a_suggestion_drops_only_that_track() {
        let mut c = playing(2);
        c.suggest("q2", tracks(10..13));
        assert!(!c.remove_suggestion("ytmusic:11").is_empty());
        let snap = c.snapshot();
        let ids: Vec<_> = snap.suggestions.iter().map(|t| t.id.as_str()).collect();
        assert_eq!(ids, ["ytmusic:10", "ytmusic:12"]);
        assert!(c.remove_suggestion("ytmusic:99").is_empty());
    }
}
