//! En qué dispositivo está la música. Con un teléfono vinculado hay un solo reproductor: si la
//! lleva él, lo que se pide aquí se le pide a él. Cuando suenan los dos, el teléfono decide cuál calla.

use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::{Mutex, PoisonError};
use std::time::{Duration, Instant};

use super::hub::Hub;
use super::protocol::{Action, LinkTrack, Message, Playback};
use super::tracks::outgoing;
use crate::model::{PlayerStatus, Track};

/// En pausa se recuerda un rato; después, lo que se elija suena aquí.
const REMEMBER: Duration = Duration::from_secs(5 * 60);
/// Canciones que se pasan de una vez.
const MOST: usize = 300;

#[derive(Debug, Clone, Default)]
struct Place {
    device: Option<String>,
    heard: Option<Instant>,
}

impl Place {
    fn next(&self, here: bool, phones: &[(String, Playback)], now: Instant) -> Self {
        let sounds = |p: &Playback| p.playing || p.loading;
        let mine = |id: &str| self.device.as_deref() == Some(id);
        if here {
            return Self::default();
        }
        let playing = phones
            .iter()
            .filter(|(_, p)| sounds(p))
            .max_by_key(|(id, _)| mine(id));
        if let Some((id, _)) = playing {
            return Self {
                device: Some(id.clone()),
                heard: Some(now),
            };
        }
        let recent = self
            .heard
            .is_some_and(|at| now.duration_since(at) < REMEMBER);
        if recent && phones.iter().any(|(id, p)| mine(id) && p.track.is_some()) {
            return self.clone();
        }
        Self::default()
    }
}

#[derive(Default)]
pub(super) struct Outlet {
    place: Mutex<Place>,
    /// El modo Vinilo toca siempre aquí.
    alone: AtomicBool,
    /// Lo último que se pasó al teléfono sonaba aquí.
    handed: AtomicBool,
    /// Cada cambio de música recibido; uno nuevo anula la búsqueda del anterior.
    turn: AtomicU32,
}

impl Outlet {
    fn lock(&self) -> std::sync::MutexGuard<'_, Place> {
        self.place.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn device(&self) -> Option<String> {
        self.lock().device.clone()
    }

    pub fn hand(&self, mine: bool) {
        self.handed.store(mine, Ordering::Relaxed);
    }

    pub fn handed(&self) -> bool {
        self.handed.load(Ordering::Relaxed)
    }

    pub fn turn(&self) -> u32 {
        self.turn.fetch_add(1, Ordering::Relaxed).wrapping_add(1)
    }

    pub fn is(&self, turn: u32) -> bool {
        self.turn.load(Ordering::Relaxed) == turn
    }
}

impl Hub {
    pub fn set_alone(&self, on: bool) {
        self.outlet.alone.store(on, Ordering::Relaxed);
    }

    /// Mira dónde suena. `true` si cambió de dispositivo.
    pub(super) fn review(&self) -> bool {
        let status = self.player.read(|c| c.state().status);
        let here = matches!(status, PlayerStatus::Playing | PlayerStatus::Loading)
            || self.outlet.alone.load(Ordering::Relaxed)
            || self.player.in_room.load(Ordering::Relaxed);
        let phones: Vec<_> = {
            let inner = self.lock();
            let party = inner.party.is_some();
            let online = inner.links.iter().filter(|l| l.active() && l.open());
            online
                .filter_map(|l| Some((l.device.clone(), l.heard()?)))
                .filter(|(_, p)| !party && p.party.is_none())
                .collect()
        };
        let mut place = self.outlet.lock();
        let next = place.next(here, &phones, Instant::now());
        let moved = next.device != place.device;
        *place = next;
        moved
    }

    /// Lo manda al teléfono si él lleva la música. `false`: toca hacerlo aquí.
    pub fn steer(&self, action: Action, value: Option<f64>) -> bool {
        self.ask(Message::Command { action, value }, |p| match action {
            Action::Play => p.playing = true,
            Action::Pause => (p.playing, p.loading) = (false, false),
            Action::Seek => p.position_ms = value.unwrap_or_default() as u32,
            Action::Volume => p.volume = value.unwrap_or_default() as f32,
            _ => {}
        })
    }

    pub fn steer_toggle(&self) -> bool {
        let Some(device) = self.outlet.device() else {
            return false;
        };
        let sounds = self
            .lock()
            .links
            .iter()
            .filter(|l| l.device == device)
            .filter_map(|l| l.heard())
            .any(|p| p.playing || p.loading);
        self.steer(if sounds { Action::Pause } else { Action::Play }, None)
    }

    /// Que el teléfono reproduzca estas canciones desde la primera.
    pub fn play_there(&self, tracks: &[Track]) -> bool {
        self.start_there(tracks.iter().take(MOST).map(outgoing).collect())
    }

    /// Que suene ya, sin perder lo que esperaba en la cola del teléfono.
    pub fn play_now_there(&self, track: &Track) -> bool {
        let Some(device) = self.outlet.device() else {
            return false;
        };
        let mut songs = vec![outgoing(track)];
        if let Some(link) = self.lock().links.iter().find(|l| l.device == device) {
            songs.extend(link.upcoming.iter().cloned());
        }
        self.start_there(songs)
    }

    pub fn enqueue_there(&self, tracks: &[Track]) -> bool {
        let tracks = tracks.iter().take(MOST).map(outgoing).collect();
        self.ask(Message::Enqueue { tracks }, |_| {})
    }

    fn start_there(&self, songs: Vec<LinkTrack>) -> bool {
        let Some(first) = songs.first().cloned() else {
            return false;
        };
        let order = Message::Transfer {
            tracks: songs,
            position_ms: 0,
            playing: true,
        };
        self.outlet.hand(false);
        self.ask(order, |p| {
            (p.playing, p.loading, p.position_ms) = (false, true, 0);
            p.duration_ms = first.duration_ms;
            p.track = Some(first);
        })
    }

    /// La pantalla responde enseguida; el teléfono lo confirma después.
    fn ask(&self, order: Message, expect: impl FnOnce(&mut Playback)) -> bool {
        let Some(device) = self.outlet.device() else {
            return false;
        };
        if self.send(&device, order).is_err() {
            return false;
        }
        {
            let mut inner = self.lock();
            let link = inner
                .links
                .iter_mut()
                .find(|l| l.device == device && l.active());
            if let Some((link, mut playback)) = link.and_then(|l| l.heard().map(|p| (l, p))) {
                expect(&mut playback);
                link.hear(playback);
            }
        }
        self.notify();
        true
    }

    /// No encontró lo que se le pidió: no se sabe qué tiene puesto hasta que lo cuente.
    pub(super) fn forget_heard(&self, device: &str) {
        let mut inner = self.lock();
        for link in inner.links.iter_mut().filter(|l| l.device == device) {
            link.hear(Playback::default());
            link.upcoming.clear();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn phone(id: &str, playing: bool) -> (String, Playback) {
        let playback = Playback {
            track: Some(LinkTrack::default()),
            playing,
            ..Playback::default()
        };
        (id.to_owned(), playback)
    }

    #[test]
    fn the_music_is_in_one_place() {
        let now = Instant::now();
        let none = Place::default();
        assert_eq!(none.next(false, &[phone("a", false)], now).device, None);
        let there = none.next(false, &[phone("a", true)], now);
        assert_eq!(there.device.as_deref(), Some("a"));
        // Suena aquí: manda lo de aquí.
        assert_eq!(there.next(true, &[phone("a", true)], now).device, None);
        // Con dos sonando no salta de uno a otro.
        let both = [phone("a", true), phone("b", true)];
        let b = none.next(false, &[phone("b", true)], now);
        assert_eq!(b.next(false, &both, now).device.as_deref(), Some("b"));
        assert_eq!(there.next(false, &both, now).device.as_deref(), Some("a"));
    }

    #[test]
    fn a_paused_phone_is_remembered_for_a_while() {
        let now = Instant::now();
        let there = Place::default().next(false, &[phone("a", true)], now);
        let soon = there.next(false, &[phone("a", false)], now + REMEMBER / 2);
        assert_eq!(soon.device.as_deref(), Some("a"));
        let late = soon.next(false, &[phone("a", false)], now + REMEMBER);
        assert_eq!(late.device, None);
        assert_eq!(soon.next(false, &[], now).device, None);
    }
}
