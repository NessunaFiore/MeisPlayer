//! Lo que informa el motor de audio. Los avisos de cargas anteriores se descartan.

use super::{Controller, Effect};
use crate::model::PlayerStatus;
use crate::player::transport::Move;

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
        self.status = status;
        self.position_ms = position_ms;
        self.duration_ms = duration_ms.or(self.duration_ms);
        let mut effects = vec![Effect::Position];
        if changed {
            effects.push(Effect::State);
        }
        if status == PlayerStatus::Playing && !self.preloaded {
            self.preloaded = true;
            let next = self.playlist.peek_next();
            if let Some(item) = next.and_then(|id| self.playlist.queue().get(id)) {
                effects.push(Effect::Preload(Box::new(item.clone())));
            }
        }
        if status == PlayerStatus::Playing && !self.asked && self.is_last() {
            self.asked = true;
            if let Some(item) = self.playlist.queue().current() {
                effects.push(Effect::Extend(Box::new(item.clone())));
            }
        }
        effects
    }

    pub fn ended(&mut self, generation: u32) -> Vec<Effect> {
        if generation != self.generation {
            return vec![];
        }
        let movement = self.playlist.advance(true);
        self.touch();
        if movement == Move::End {
            let effects = self.stop();
            self.finished = true;
            return effects;
        }
        self.follow(movement)
    }

    pub fn failed(&mut self, generation: u32, code: &str) -> Vec<Effect> {
        if generation != self.generation {
            return vec![];
        }
        self.loaded = false;
        self.status = PlayerStatus::Error;
        self.error = Some(code.to_owned());
        vec![Effect::State]
    }
}
