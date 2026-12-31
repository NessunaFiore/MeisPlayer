//! Lo que informa el motor de audio. Los avisos de cargas anteriores se descartan.

use super::{Controller, Effect};
use crate::model::{PlayerStatus, RepeatMode};
use crate::player::transport::Move;

/// Saltos seguidos antes de parar (sin conexión fallarían todas).
const MAX_SKIPS: u8 = 3;

impl Controller {
    /// El motor de audio se (re)conectó: hay que volver a darle la pista.
    pub fn ready(&mut self) -> Vec<Effect> {
        let autoplay = matches!(self.status, PlayerStatus::Playing | PlayerStatus::Loading);
        let mut effects = vec![Effect::Volume, Effect::State];
        if self.loaded {
            effects.extend(self.load(self.position_ms, autoplay));
        }
        effects
    }

    pub fn report(
        &mut self,
        generation: u32,
        status: PlayerStatus,
        position_ms: u32,
        duration_ms: Option<u32>,
    ) -> Vec<Effect> {
        if generation != self.generation || !self.loaded {
            return vec![];
        }
        let changed =
            status != self.status || (duration_ms.is_some() && duration_ms != self.duration_ms);
        if status == PlayerStatus::Playing {
            self.skipped = 0;
        }
        self.status = status;
        self.position_ms = position_ms;
        self.duration_ms = duration_ms.or(self.duration_ms);
        let mut effects = vec![Effect::Position];
        if changed {
            effects.push(Effect::State);
        }
        if status == PlayerStatus::Playing && !self.preloaded {
            self.preloaded = true;
            if let Some(item) = self.coming() {
                effects.push(Effect::Preload(Box::new(item)));
            }
        }
        if status == PlayerStatus::Playing && self.wants_suggestions() {
            if let Some(item) = self.playlist.last().cloned() {
                if self.asked.as_ref() != Some(&item.item_id) {
                    self.asked = Some(item.item_id.clone());
                    effects.push(Effect::Extend(Box::new(item)));
                }
            }
        }
        effects
    }

    pub fn ended(&mut self, generation: u32) -> Vec<Effect> {
        if generation != self.generation {
            return vec![];
        }
        let movement = self.advance(true);
        self.touch();
        if movement == Move::End {
            let effects = self.stop();
            self.finished = true;
            return effects;
        }
        self.follow(movement)
    }

    /// Salta la pista que no se puede reproducir, sin recorrer toda la cola si fallan todas.
    pub fn failed(&mut self, generation: u32, code: &str) -> Vec<Effect> {
        let wanted = matches!(self.status, PlayerStatus::Playing | PlayerStatus::Loading);
        if generation != self.generation || !wanted || self.playlist.repeat() == RepeatMode::One {
            return self.hold(generation, code);
        }
        if self.skipped < MAX_SKIPS {
            let movement = self.advance(false);
            if movement == Move::Changed {
                self.skipped += 1;
                self.touch();
                return self.follow(movement);
            }
        }
        self.hold(generation, code)
    }

    /// Se queda en la pista y muestra el error.
    pub fn hold(&mut self, generation: u32, code: &str) -> Vec<Effect> {
        if generation != self.generation {
            return vec![];
        }
        self.skipped = 0;
        self.loaded = false;
        self.status = PlayerStatus::Error;
        self.error = Some(code.to_owned());
        vec![Effect::State]
    }
}
