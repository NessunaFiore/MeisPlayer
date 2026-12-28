//! Cola + orden + repetición: decide qué suena después y antes.

use super::order::Order;
use super::queue::Queue;
use crate::model::{QueueItem, QueueSnapshot, RepeatMode, Track};

/// Pasados estos milisegundos, "anterior" reinicia la pista.
const RESTART_AFTER_MS: u32 = 3000;

#[derive(Debug, PartialEq)]
pub enum Move {
    /// Otro elemento pasó a ser el actual.
    Changed,
    Restart,
    End,
}

pub struct PlayQueue {
    queue: Queue,
    order: Order,
    repeat: RepeatMode,
}

impl PlayQueue {
    pub fn new(rng: fastrand::Rng) -> Self {
        Self {
            queue: Queue::default(),
            order: Order::new(rng),
            repeat: RepeatMode::Off,
        }
    }

    pub fn queue(&self) -> &Queue {
        &self.queue
    }

    pub fn shuffle(&self) -> bool {
        self.order.shuffle()
    }

    pub fn repeat(&self) -> RepeatMode {
        self.repeat
    }

    pub fn set_repeat(&mut self, repeat: RepeatMode) {
        self.repeat = repeat;
    }

    pub fn set_shuffle(&mut self, shuffle: bool) {
        let current = self.queue.current_id().map(str::to_owned);
        self.order
            .rebuild(shuffle, self.queue.ids(), current.as_deref());
    }

    fn resync(&mut self) {
        if !self.order.shuffle() {
            self.set_shuffle(false);
        }
    }

    pub fn replace(&mut self, tracks: Vec<Track>, start: usize) {
        self.queue.replace(tracks, start);
        self.set_shuffle(self.order.shuffle());
    }

    pub fn add(&mut self, tracks: Vec<Track>) {
        let current = self.queue.current_id().map(str::to_owned);
        let ids = self.queue.append(tracks);
        self.order.append(ids, current.as_deref());
        self.resync();
    }

    /// Al final de todo y en este orden, también en aleatorio.
    pub fn continue_with(&mut self, tracks: Vec<Track>) {
        let last = self.order.last().cloned();
        let ids = self.queue.append(tracks);
        self.order.insert_after(ids, last.as_deref());
        self.resync();
    }

    /// La última que sonará.
    pub fn last(&self) -> Option<&QueueItem> {
        self.order.last().and_then(|id| self.queue.get(id))
    }

    /// Detrás de la que suena y de las que ya se pidieron así.
    pub fn play_next(&mut self, tracks: Vec<Track>) {
        let waits = |tail: &str| {
            let ids = self.order.ids().iter();
            ids.skip_while(|id| Some(id.as_str()) != self.queue.current_id())
                .any(|id| id == tail)
        };
        // Si se saltó más allá de ellas, ya no cuentan.
        if !self.queue.next_tail().is_some_and(waits) {
            self.queue.forget_next_tail();
        }
        let (ids, anchor) = self.queue.insert_next(tracks);
        self.order.insert_after(ids, anchor.as_deref());
        self.resync();
    }

    /// Inserta justo detrás del actual y pasa a él.
    pub fn play_now(&mut self, track: Track) {
        self.queue.forget_next_tail();
        let (ids, anchor) = self.queue.insert_next(vec![track]);
        let first = ids.first().cloned();
        self.order.insert_after(ids, anchor.as_deref());
        if let Some(id) = first {
            self.jump(&id);
        }
    }

    pub fn remove(&mut self, id: &str) -> bool {
        // En aleatorio, al quitar el actual sigue el siguiente del orden, no de la lista.
        let follower = (self.queue.current_id() == Some(id) && self.order.shuffle())
            .then(|| self.order.after(id).cloned())
            .flatten();
        let removed = self.queue.remove(id);
        self.order.remove(id);
        if let Some(next) = follower {
            self.queue.set_current(&next);
        }
        removed
    }

    pub fn move_item(&mut self, id: &str, to: usize) -> bool {
        let moved = self.queue.move_to(id, to);
        self.resync();
        moved
    }

    pub fn jump(&mut self, id: &str) -> bool {
        self.queue.set_current(id)
    }

    pub fn clear(&mut self) {
        self.queue.clear();
        self.set_shuffle(self.order.shuffle());
    }

    pub fn restore(&mut self, queue: Queue, shuffle: bool, repeat: RepeatMode) {
        self.queue = queue;
        self.repeat = repeat;
        self.set_shuffle(shuffle);
    }

    /// `auto` es el final natural de la pista; solo entonces actúa "repetir una".
    pub fn advance(&mut self, auto: bool) -> Move {
        let Some(current) = self.queue.current_id().map(str::to_owned) else {
            return Move::End;
        };
        if auto && self.repeat == RepeatMode::One {
            return Move::Restart;
        }
        if let Some(next) = self.order.after(&current).cloned() {
            self.queue.set_current(&next);
            return Move::Changed;
        }
        if self.repeat == RepeatMode::Off {
            return Move::End;
        }
        self.order.new_cycle(Some(&current));
        match self.order.first().cloned() {
            Some(first) if first != current => {
                self.queue.set_current(&first);
                Move::Changed
            }
            _ => Move::Restart,
        }
    }

    pub fn retreat(&mut self, position_ms: u32) -> Move {
        let Some(current) = self.queue.current_id().map(str::to_owned) else {
            return Move::End;
        };
        if position_ms > RESTART_AFTER_MS {
            return Move::Restart;
        }
        let wraps = self.repeat != RepeatMode::Off;
        let previous = self
            .order
            .before(&current)
            .or_else(|| wraps.then(|| self.order.last()).flatten())
            .cloned();
        match previous {
            Some(id) if id != current => {
                self.queue.set_current(&id);
                Move::Changed
            }
            _ => Move::Restart,
        }
    }

    /// El que sonará al terminar el actual, si ya se sabe (para precargar).
    pub fn peek_next(&self) -> Option<&str> {
        let current = self.queue.current_id()?;
        if self.repeat == RepeatMode::One {
            return None;
        }
        self.order
            .after(current)
            .or_else(|| {
                (self.repeat == RepeatMode::All && !self.order.shuffle())
                    .then(|| self.order.first())
                    .flatten()
            })
            .map(String::as_str)
            .filter(|next| *next != current)
    }

    pub fn snapshot(&self, version: u32) -> QueueSnapshot {
        let current = self.queue.current_id();
        let ids = self.order.ids();
        let at = ids.iter().position(|id| Some(id.as_str()) == current);
        let (played, upcoming) = at.map_or((&[][..], &[][..]), |at| (&ids[..at], &ids[at + 1..]));
        QueueSnapshot {
            items: self.queue.items().to_vec(),
            current_item_id: current.map(str::to_owned),
            played_ids: played.to_vec(),
            upcoming_ids: upcoming.to_vec(),
            suggestions: vec![],
            shuffle: self.order.shuffle(),
            repeat: self.repeat,
            version,
        }
    }
}

#[cfg(test)]
#[path = "transport_tests.rs"]
mod tests;
