//! Seguir una sala: la cola y el minuto los manda ella.

use super::{Controller, Effect};
use crate::model::{PlayerStatus, RepeatMode, Track};

/// Diferencia de minuto que no se corrige: un salto se oiría más que el desfase.
const DRIFT_MS: u32 = 2_500;

/// Cómo debe quedar el reproductor.
pub struct Wanted {
    /// Elemento que ya está en la cola, si lo está, y su canción.
    pub items: Vec<(Option<String>, Track)>,
    pub current: Option<usize>,
    pub position_ms: u32,
    pub playing: bool,
}

/// Lo que se compara para saber si alguien tocó algo aquí.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct Seen {
    pub ids: Vec<String>,
    pub current: Option<String>,
    /// `None` si la canción falló: no es una pausa.
    pub playing: Option<bool>,
    /// Terminó la última de la cola.
    pub ended: bool,
    pub seeks: u32,
    pub position_ms: u32,
}

impl Controller {
    pub fn seen(&self) -> Seen {
        let queue = self.playlist.queue();
        Seen {
            ids: queue.ids(),
            current: queue.current_id().map(str::to_owned),
            playing: match self.status {
                PlayerStatus::Error => None,
                status => Some(matches!(
                    status,
                    PlayerStatus::Playing | PlayerStatus::Loading
                )),
            },
            ended: self.finished,
            seeks: self.seeks,
            position_ms: self.position_ms,
        }
    }

    /// Deja la cola como la de la sala sin cortar lo que ya suena bien. Devuelve los ids, en orden.
    pub fn follow_room(&mut self, wanted: Wanted) -> (Vec<String>, Vec<Effect>) {
        let before = self.playlist.queue().ids();
        let playing_id = self.playlist.queue().current_id().map(str::to_owned);
        let (shuffle, repeat) = (self.playlist.shuffle(), self.playlist.repeat());
        self.playlist.set_shuffle(false);
        self.playlist.set_repeat(RepeatMode::Off);
        let mut ids: Vec<String> = Vec::with_capacity(wanted.items.len());
        for (known, track) in wanted.items {
            let id = known
                .filter(|id| before.contains(id) && !ids.contains(id))
                .or_else(|| {
                    self.playlist.add(vec![track]);
                    self.playlist.queue().ids().pop()
                });
            ids.extend(id);
        }
        // Primero se elige la actual: quitar la que suena haría saltar a otra.
        let current = wanted.current.and_then(|i| ids.get(i)).cloned();
        if let Some(id) = &current {
            self.playlist.jump(id);
        }
        for id in before.iter().filter(|id| !ids.contains(id)) {
            self.playlist.remove(id);
        }
        for (index, id) in ids.iter().enumerate() {
            if self.playlist.queue().ids().get(index) != Some(id) {
                self.playlist.move_item(id, index);
            }
        }
        let mut effects = Vec::new();
        if before != ids || current != playing_id || shuffle || repeat != RepeatMode::Off {
            effects = self.queue_changed();
        }
        effects.extend(self.settle(
            current.is_some(),
            current == playing_id,
            &wanted.playing,
            wanted.position_ms,
        ));
        (ids, effects)
    }

    fn settle(&mut self, any: bool, same: bool, playing: &bool, at: u32) -> Vec<Effect> {
        if !any {
            return if self.loaded { self.stop() } else { vec![] };
        }
        // Si ya habría terminado, se deja acabar para que la sala pase a la siguiente.
        let end = self
            .current_duration()
            .map_or(u32::MAX, |d| d.saturating_sub(1_500));
        let at = at.min(end);
        if !same || (!self.loaded && *playing && self.status != PlayerStatus::Error) {
            return self.load(at, *playing);
        }
        let mut effects = match (self.status, playing) {
            (PlayerStatus::Paused | PlayerStatus::Idle, true) => self.play(),
            (PlayerStatus::Playing | PlayerStatus::Loading, false) => self.pause(),
            _ => vec![],
        };
        if self.status != PlayerStatus::Loading && self.position_ms.abs_diff(at) > DRIFT_MS {
            effects.extend(self.seek(at));
        }
        effects
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::PlayQueue;
    use super::*;
    use crate::model::TrackRef;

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

    fn follow(
        c: &mut Controller,
        items: Vec<(Option<String>, Track)>,
        current: usize,
        at: u32,
        playing: bool,
    ) -> (Vec<String>, Vec<Effect>) {
        c.follow_room(Wanted {
            items,
            current: Some(current),
            position_ms: at,
            playing,
        })
    }

    fn keep(ids: &[String], tracks: &[u32]) -> Vec<(Option<String>, Track)> {
        ids.iter()
            .cloned()
            .map(Some)
            .chain(std::iter::repeat(None))
            .zip(tracks)
            .map(|(id, n)| (id, track(*n)))
            .collect()
    }

    #[test]
    fn replaces_the_queue_and_joins_midway() {
        let mut c = Controller::new(PlayQueue::new(fastrand::Rng::with_seed(1)));
        c.replace(vec![track(8), track(9)], 0, true);
        let (ids, effects) = follow(&mut c, keep(&[], &[1, 2, 3]), 1, 60_000, true);
        assert_eq!(c.seen().ids, ids);
        assert_eq!(c.seen().current.as_deref(), Some(ids[1].as_str()));
        assert!(effects.contains(&Effect::Load {
            start_ms: 60_000,
            autoplay: true
        }));
    }

    #[test]
    fn a_new_song_does_not_touch_the_audio() {
        let mut c = Controller::new(PlayQueue::new(fastrand::Rng::with_seed(1)));
        let (ids, _) = follow(&mut c, keep(&[], &[1, 2]), 0, 0, true);
        c.report(c.generation, PlayerStatus::Playing, 30_000, None);
        let (more, effects) = follow(&mut c, keep(&ids, &[1, 2, 3]), 0, 31_000, true);
        assert_eq!(more.len(), 3);
        assert_eq!(effects, vec![Effect::Queue]);
        // En otro orden, y sin la segunda.
        let items = vec![
            (Some(more[0].clone()), track(1)),
            (Some(more[2].clone()), track(3)),
        ];
        let (fewer, effects) = follow(&mut c, items, 0, 31_000, true);
        assert_eq!(fewer, [more[0].clone(), more[2].clone()]);
        assert_eq!(effects, vec![Effect::Queue]);
    }

    #[test]
    fn corrects_the_minute_only_when_it_is_far() {
        let mut c = Controller::new(PlayQueue::new(fastrand::Rng::with_seed(1)));
        let (ids, _) = follow(&mut c, keep(&[], &[1]), 0, 0, true);
        c.report(c.generation, PlayerStatus::Playing, 30_000, None);
        assert!(follow(&mut c, keep(&ids, &[1]), 0, 32_000, true)
            .1
            .is_empty());
        assert!(follow(&mut c, keep(&ids, &[1]), 0, 50_000, true)
            .1
            .contains(&Effect::Seek(50_000)));
        assert!(follow(&mut c, keep(&ids, &[1]), 0, 50_000, false)
            .1
            .contains(&Effect::Pause));
    }
}
