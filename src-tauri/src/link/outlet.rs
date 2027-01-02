//! En qué dispositivo está la música. Con un teléfono vinculado hay un solo reproductor: si la
//! lleva él, lo que se pide aquí se le pide a él. Cuando suenan los dos, el teléfono decide cuál calla.

use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::{Arc, Mutex, PoisonError};
use std::time::Instant;

use super::bring::{pass, Held};
use super::connection::clock;
use super::hub::Hub;
use super::protocol::{Action, LinkTrack, Message, Playback};
use super::resume::Resume;
use super::tracks::outgoing;
use crate::model::{PlayerStatus, Track};

/// Canciones que se pasan de una vez.
const MOST: usize = 300;

/// Un teléfono conectado: lo que tiene puesto y cuándo sonó por última vez.
struct Phone {
    id: String,
    playback: Playback,
    sounded: i64,
}

#[derive(Debug, Clone, Default)]
struct Place {
    device: Option<String>,
    /// Última vez que sonó este equipo.
    here: i64,
}

impl Place {
    /// Está donde suena; si no suena nada, donde sonó por última vez.
    fn next(&self, here: bool, phones: &[Phone], now: i64) -> Self {
        if here {
            return Self {
                device: None,
                here: now,
            };
        }
        let mine = |p: &Phone| self.device.as_deref() == Some(p.id.as_str());
        let playing = phones.iter().filter(|p| p.playback.sounds());
        let phone = playing.max_by_key(|p| mine(p)).or_else(|| {
            let left = phones.iter().filter(|p| p.playback.track.is_some());
            left.max_by_key(|p| (p.sounded, mine(p)))
                .filter(|p| p.sounded > self.here)
        });
        Self {
            device: phone.map(|p| p.id.clone()),
            here: self.here,
        }
    }
}

#[derive(Default)]
pub(super) struct Outlet {
    place: Mutex<Place>,
    resume: Mutex<Resume>,
    held: Mutex<Held>,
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

    pub fn resume(&self) -> std::sync::MutexGuard<'_, Resume> {
        self.resume.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn held(&self) -> std::sync::MutexGuard<'_, Held> {
        self.held.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn heard_here(&self, at: i64) {
        let mut place = self.lock();
        place.here = place.here.max(at);
    }

    /// Cuánto lleva callado este equipo, si sonó alguna vez.
    pub fn idle(&self) -> Option<u64> {
        let here = self.lock().here;
        (here > 0).then(|| u64::try_from(clock() - here).unwrap_or_default())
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
    pub(super) fn review(self: &Arc<Self>) -> bool {
        let status = self.player.read(|c| c.state().status);
        let here = matches!(status, PlayerStatus::Playing | PlayerStatus::Loading)
            || self.outlet.alone.load(Ordering::Relaxed)
            || self.player.in_room.load(Ordering::Relaxed);
        let phones: Vec<_> = {
            let inner = self.lock();
            let party = inner.party.is_some();
            let now = Instant::now();
            let online = inner.links.iter();
            online
                .filter(|l| l.active() && l.open() && !l.silent(now))
                .filter_map(|l| {
                    Some(Phone {
                        id: l.device.clone(),
                        playback: l.heard()?,
                        sounded: l.sounded,
                    })
                })
                .filter(|p| !party && p.playback.party.is_none())
                .collect()
        };
        let moved = {
            let mut place = self.outlet.lock();
            let next = place.next(here, &phones, clock());
            let moved = next.device != place.device;
            *place = next;
            moved
        };
        self.remember(here);
        moved
    }

    /// Lo manda al teléfono si él lleva la música. `false`: toca hacerlo aquí.
    pub fn steer(self: &Arc<Self>, action: Action, value: Option<f64>) -> bool {
        if self.bring(action, value) {
            return true;
        }
        if let (Action::Pause, Some(id)) = (action, self.outlet.device()) {
            self.outlet.held().pause(id, Instant::now());
        }
        self.ask(Message::Command { action, value }, |p, next| match action {
            Action::Next | Action::Previous => pass(p, next, action == Action::Next),
            Action::Play => p.playing = true,
            Action::Pause => (p.playing, p.loading, p.idle_ms) = (false, false, Some(0)),
            Action::Seek => p.position_ms = value.unwrap_or_default() as u32,
            Action::Volume => p.volume = value.unwrap_or_default() as f32,
            _ => {}
        })
    }

    pub fn steer_toggle(self: &Arc<Self>) -> bool {
        let sounds = self.outlet.device().is_some_and(|id| self.sounding(&id));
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
        self.ask(Message::Enqueue { tracks }, |_, _| {})
    }

    fn start_there(&self, songs: Vec<LinkTrack>) -> bool {
        let Some(first) = songs.first().cloned() else {
            return false;
        };
        // En pausa allí: lo que se elige aquí suena aquí.
        if !self.outlet.device().is_some_and(|id| self.sounding(&id)) {
            return false;
        }
        let order = Message::Transfer {
            tracks: songs,
            position_ms: 0,
            playing: true,
        };
        self.outlet.hand(false);
        self.ask(order, |p, _| {
            (p.playing, p.loading, p.position_ms) = (false, true, 0);
            p.duration_ms = first.duration_ms;
            p.track = Some(first);
        })
    }

    /// La pantalla responde enseguida; el teléfono lo confirma después.
    fn ask(&self, order: Message, expect: impl FnOnce(&mut Playback, &mut Vec<LinkTrack>)) -> bool {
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
                playback.idle_ms = None;
                expect(&mut playback, &mut link.upcoming);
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

    fn phone(id: &str, playing: bool, sounded: i64) -> Phone {
        let playback = Playback {
            track: Some(LinkTrack::default()),
            playing,
            ..Playback::default()
        };
        Phone {
            id: id.to_owned(),
            playback,
            sounded,
        }
    }

    #[test]
    fn the_music_is_in_one_place() {
        let none = Place::default();
        assert_eq!(none.next(false, &[phone("a", false, 0)], 10).device, None);
        let there = none.next(false, &[phone("a", true, 10)], 10);
        assert_eq!(there.device.as_deref(), Some("a"));
        // Suena aquí: manda lo de aquí.
        let here = there.next(true, &[phone("a", true, 20)], 20);
        assert_eq!((here.device, here.here), (None, 20));
        // Con dos sonando no salta de uno a otro.
        let both = [phone("a", true, 30), phone("b", true, 30)];
        let b = none.next(false, &[phone("b", true, 30)], 30);
        assert_eq!(b.next(false, &both, 30).device.as_deref(), Some("b"));
        assert_eq!(there.next(false, &both, 30).device.as_deref(), Some("a"));
    }

    #[test]
    fn in_silence_it_is_where_it_last_played() {
        let here = Place::default().next(true, &[], 1_000);
        // Se pausa aquí y se vuelve a pulsar aquí: no se mueve.
        let paused = here.next(false, &[phone("a", false, 900)], 2_000);
        assert_eq!(paused.device, None);
        let there = here.next(false, &[phone("a", false, 5_000)], 90_000_000);
        assert_eq!(there.device.as_deref(), Some("a"));
        assert_eq!(there.next(false, &[], 90_000_000).device, None);
    }
}
