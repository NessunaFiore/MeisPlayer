//! Máquina de estados del reproductor. Pura: devuelve efectos, no los ejecuta.

use super::extend::Suggested;
use super::transport::{Move, PlayQueue};
use crate::model::{PlayerState, PlayerStatus, QueueItem, Track};

#[derive(Debug, PartialEq)]
pub enum Effect {
    Load {
        start_ms: u32,
        autoplay: bool,
    },
    Play,
    Pause,
    Seek(u32),
    Volume,
    Stop,
    State,
    Position,
    Queue,
    Preload(Box<QueueItem>),
    /// Hay que buscar canciones parecidas a la última de la cola.
    Extend(Box<QueueItem>),
}

pub struct Controller {
    pub playlist: PlayQueue,
    status: PlayerStatus,
    position_ms: u32,
    duration_ms: Option<u32>,
    pub volume: f32,
    pub muted: bool,
    error: Option<String>,
    /// Aumenta en cada carga; los informes de cargas anteriores se ignoran.
    pub generation: u32,
    loaded: bool,
    preloaded: bool,
    /// Última de la cola para la que ya se pidieron parecidas en esta carga.
    asked: Option<String>,
    pub(super) suggested: Suggested,
    /// Aumenta cada vez que se cambia de minuto a mano.
    seeks: u32,
    /// La última terminó y no había más.
    pub(super) finished: bool,
    pub(super) consecutive_errors: u8,
    version: u32,
}

impl Controller {
    pub fn new(playlist: PlayQueue) -> Self {
        Self {
            playlist,
            status: PlayerStatus::Idle,
            position_ms: 0,
            duration_ms: None,
            volume: 0.7,
            muted: false,
            error: None,
            generation: 0,
            loaded: false,
            preloaded: false,
            asked: None,
            suggested: Suggested::default(),
            seeks: 0,
            finished: false,
            consecutive_errors: 0,
            version: 0,
        }
    }

    pub fn state(&self) -> PlayerState {
        PlayerState {
            status: self.status,
            item: self.playlist.queue().current().cloned(),
            position_ms: self.position_ms,
            duration_ms: self.duration_ms,
            volume: self.volume,
            muted: self.muted,
            error: self.error.clone(),
        }
    }

    pub fn position(&self) -> (u32, Option<u32>) {
        (self.position_ms, self.duration_ms)
    }

    pub fn snapshot(&self) -> crate::model::QueueSnapshot {
        crate::model::QueueSnapshot {
            suggestions: self.suggested.tracks.clone(),
            ..self.playlist.snapshot(self.version)
        }
    }

    /// Deja la sesión anterior lista, sin cargar audio todavía.
    pub fn restored(&mut self, position_ms: u32) {
        self.position_ms = position_ms;
        self.duration_ms = self.current_duration();
        self.status = if self.playlist.queue().current().is_some() {
            PlayerStatus::Paused
        } else {
            PlayerStatus::Idle
        };
    }

    pub(super) fn current_duration(&self) -> Option<u32> {
        self.playlist.queue().current()?.track.duration_ms
    }

    pub(super) fn load(&mut self, start_ms: u32, autoplay: bool) -> Vec<Effect> {
        if self.playlist.queue().current().is_none() {
            return self.stop();
        }
        self.generation += 1;
        self.loaded = true;
        self.preloaded = false;
        self.asked = None;
        self.finished = false;
        self.error = None;
        self.position_ms = start_ms;
        self.duration_ms = self.current_duration();
        self.status = if autoplay {
            PlayerStatus::Loading
        } else {
            PlayerStatus::Paused
        };
        vec![Effect::Load { start_ms, autoplay }, Effect::State]
    }

    pub fn play(&mut self) -> Vec<Effect> {
        if self.playlist.queue().current().is_none() {
            return vec![];
        }
        self.consecutive_errors = 0;
        if !self.loaded || self.status == PlayerStatus::Error {
            return self.load(self.position_ms, true);
        }
        self.status = PlayerStatus::Playing;
        vec![Effect::Play, Effect::State]
    }

    pub fn pause(&mut self) -> Vec<Effect> {
        if !matches!(self.status, PlayerStatus::Playing | PlayerStatus::Loading) {
            return vec![];
        }
        self.status = PlayerStatus::Paused;
        vec![Effect::Pause, Effect::State]
    }

    pub fn toggle(&mut self) -> Vec<Effect> {
        match self.status {
            PlayerStatus::Playing | PlayerStatus::Loading => self.pause(),
            _ => self.play(),
        }
    }

    pub fn stop(&mut self) -> Vec<Effect> {
        self.generation += 1;
        self.loaded = false;
        self.finished = false;
        self.consecutive_errors = 0;
        self.position_ms = 0;
        self.error = None;
        self.status = if self.playlist.queue().current().is_some() {
            PlayerStatus::Paused
        } else {
            self.duration_ms = None;
            PlayerStatus::Idle
        };
        vec![Effect::Stop, Effect::State]
    }

    fn follow(&mut self, movement: Move) -> Vec<Effect> {
        match movement {
            Move::Changed => {
                let mut effects = self.load(0, true);
                effects.push(Effect::Queue);
                effects
            }
            Move::Restart => self.load(0, true),
            Move::End => vec![],
        }
    }

    pub fn next(&mut self) -> Vec<Effect> {
        self.consecutive_errors = 0;
        let movement = self.advance(false);
        self.touch();
        self.follow(movement)
    }

    pub fn previous(&mut self) -> Vec<Effect> {
        if self.position_ms > 3000 && self.loaded {
            return self.seek(0);
        }
        let movement = self.playlist.retreat(self.position_ms);
        self.touch();
        self.follow(movement)
    }

    pub fn seek(&mut self, position_ms: u32) -> Vec<Effect> {
        self.seeks = self.seeks.wrapping_add(1);
        let limit = self.duration_ms.unwrap_or(u32::MAX);
        self.position_ms = position_ms.min(limit);
        let mut effects = vec![Effect::Position];
        if self.loaded {
            effects.insert(0, Effect::Seek(self.position_ms));
        }
        effects
    }

    pub fn set_volume(&mut self, volume: f32) -> Vec<Effect> {
        self.volume = volume.clamp(0.0, 1.0);
        self.muted = false;
        vec![Effect::Volume, Effect::State]
    }

    pub fn set_muted(&mut self, muted: bool) -> Vec<Effect> {
        self.muted = muted;
        vec![Effect::Volume, Effect::State]
    }

    /// Aumenta con cada cambio de la cola.
    pub fn version(&self) -> u32 {
        self.version
    }

    /// Sigue lo que sonaba en otro dispositivo, en su mismo orden y minuto.
    pub fn take_over(&mut self, tracks: Vec<Track>, at: u32, autoplay: bool) -> Vec<Effect> {
        self.playlist.set_shuffle(false);
        self.playlist.replace(tracks, 0);
        self.suggested = Suggested::default();
        let mut effects = self.queue_changed();
        effects.extend(self.load(at, autoplay));
        effects
    }

    pub(super) fn touch(&mut self) {
        self.version = self.version.wrapping_add(1);
    }

    pub(super) fn queue_changed(&mut self) -> Vec<Effect> {
        self.touch();
        self.review_suggestions();
        self.preloaded = false;
        vec![Effect::Queue]
    }

    pub fn replace(&mut self, tracks: Vec<Track>, start: usize, autoplay: bool) -> Vec<Effect> {
        self.consecutive_errors = 0;
        self.playlist.replace(tracks, start);
        self.suggested = Suggested::default();
        let mut effects = self.queue_changed();
        effects.extend(self.load(0, autoplay));
        effects
    }

    /// Edita la cola; si cambia el elemento actual, carga el nuevo.
    pub fn edit(&mut self, change: impl FnOnce(&mut PlayQueue)) -> Vec<Effect> {
        let before = self.playlist.queue().current_id().map(str::to_owned);
        change(&mut self.playlist);
        let mut effects = self.queue_changed();
        if self.playlist.queue().current_id() == before.as_deref() {
            return effects;
        }
        let playing = matches!(self.status, PlayerStatus::Playing | PlayerStatus::Loading);
        if playing {
            effects.extend(self.load(0, true));
        } else {
            effects.extend(self.stop());
            self.duration_ms = self.current_duration();
        }
        effects
    }

    pub fn play_now(&mut self, track: Track) -> Vec<Effect> {
        self.playlist.play_now(track);
        let mut effects = self.queue_changed();
        effects.extend(self.load(0, true));
        effects
    }

    pub fn jump(&mut self, item_id: &str) -> Vec<Effect> {
        if !self.playlist.jump(item_id) {
            return vec![];
        }
        let mut effects = self.queue_changed();
        effects.extend(self.load(0, true));
        effects
    }
}

#[path = "controller_party.rs"]
mod party;
#[path = "controller_reports.rs"]
mod reports;
pub use party::{Seen, Wanted};
#[cfg(test)]
#[path = "controller_tests.rs"]
mod tests;
