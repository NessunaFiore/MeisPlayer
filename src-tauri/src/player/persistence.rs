//! Guardar y restaurar cola, pista, posición y modos.

use rusqlite::{params, Connection, OptionalExtension};
use serde::{Deserialize, Serialize};

use super::controller::Controller;
use super::queue::Queue;
use crate::error::AppResult;
use crate::model::{QueueItem, RepeatMode};

#[derive(Debug, Serialize, Deserialize)]
pub struct Saved {
    items: Vec<QueueItem>,
    current: Option<String>,
    position_ms: u32,
    shuffle: bool,
    repeat: RepeatMode,
    volume: f32,
    muted: bool,
}

impl Saved {
    pub fn capture(controller: &Controller) -> Self {
        let queue = controller.playlist.queue();
        Self {
            items: queue.items().to_vec(),
            current: queue.current_id().map(str::to_owned),
            position_ms: controller.position().0,
            shuffle: controller.playlist.shuffle(),
            repeat: controller.playlist.repeat(),
            volume: controller.volume,
            muted: controller.muted,
        }
    }

    /// Estado traído de la versión 5.
    pub fn imported(
        items: Vec<QueueItem>,
        current: Option<String>,
        position_ms: u32,
        shuffle: bool,
        repeat: RepeatMode,
        volume: f32,
    ) -> Self {
        Self {
            items,
            current,
            position_ms,
            shuffle,
            repeat,
            volume: volume.clamp(0.0, 1.0),
            muted: false,
        }
    }

    pub fn apply(self, controller: &mut Controller) {
        let mut queue = Queue::default();
        queue.restore(self.items, self.current);
        controller
            .playlist
            .restore(queue, self.shuffle, self.repeat);
        controller.volume = self.volume.clamp(0.0, 1.0);
        controller.muted = self.muted;
        controller.restored(self.position_ms);
    }
}

pub fn save(connection: &mut Connection, saved: &Saved) -> AppResult<()> {
    connection.execute(
        "INSERT INTO queue_state(id, snapshot) VALUES(1, ?1)
         ON CONFLICT(id) DO UPDATE SET snapshot = excluded.snapshot",
        params![serde_json::to_string(saved)?],
    )?;
    Ok(())
}

pub fn load(connection: &mut Connection) -> AppResult<Option<Saved>> {
    let raw: Option<String> = connection
        .query_row("SELECT snapshot FROM queue_state WHERE id = 1", [], |row| {
            row.get(0)
        })
        .optional()?;
    // Una instantánea ilegible se descarta: empezar con la cola vacía.
    Ok(raw.and_then(|text| serde_json::from_str(&text).ok()))
}
