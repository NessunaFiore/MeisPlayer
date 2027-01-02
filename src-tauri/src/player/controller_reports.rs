//! Lo que informa el motor de audio. Los avisos de cargas anteriores se descartan.

use super::{Controller, Effect};
use crate::model::{PlayerStatus, RepeatMode};
use crate::player::transport::Move;

/// Máximo de pistas seguidas que se saltan automáticamente al fallar.
const MAX_ERROR_SKIPS: u8 = 3;

impl Controller {
    /// Audio was loaded in this session; a queue restored at startup has not been.
    pub fn started(&self) -> bool {
        self.loaded
    }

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
        if status == PlayerStatus::Playing {
            self.consecutive_errors = 0;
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

    /// Pasa de canción como está: en pausa no empieza a sonar.
    pub fn pass(&mut self, forward: bool) -> Vec<Effect> {
        if matches!(self.status, PlayerStatus::Playing | PlayerStatus::Loading) {
            return if forward {
                self.next()
            } else {
                self.previous()
            };
        }
        let movement = if forward {
            self.advance(false)
        } else {
            self.playlist.retreat(self.position_ms)
        };
        self.touch();
        if movement == Move::End {
            return vec![];
        }
        let mut effects = self.stop();
        self.duration_ms = self.current_duration();
        effects.push(Effect::Queue);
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

    pub fn failed(&mut self, generation: u32, code: &str, in_room: bool) -> Vec<Effect> {
        if generation != self.generation {
            return vec![];
        }
        let was_playing = matches!(self.status, PlayerStatus::Playing | PlayerStatus::Loading);
        let can_skip = was_playing
            && !in_room
            && self.playlist.repeat() != RepeatMode::One
            && self.consecutive_errors < MAX_ERROR_SKIPS;
        if can_skip {
            let movement = self.advance(true);
            self.touch();
            if movement == Move::Changed {
                self.consecutive_errors += 1;
                return self.follow(movement);
            }
        }
        self.loaded = false;
        self.status = PlayerStatus::Error;
        self.error = Some(code.to_owned());
        vec![Effect::State]
    }
}
