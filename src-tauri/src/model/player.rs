use serde::{Deserialize, Serialize};
use ts_rs::TS;

use super::Track;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct QueueItem {
    pub item_id: String,
    pub track: Track,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize, TS)]
#[serde(rename_all = "lowercase")]
#[ts(export)]
pub enum RepeatMode {
    #[default]
    Off,
    All,
    One,
}

#[derive(Debug, Clone, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct QueueSnapshot {
    pub items: Vec<QueueItem>,
    pub current_item_id: Option<String>,
    /// Las que van antes de la actual, en su orden.
    pub played_ids: Vec<String>,
    pub upcoming_ids: Vec<String>,
    /// Parecidas que sonarán al terminar la cola, si no se repite.
    pub suggestions: Vec<Track>,
    pub shuffle: bool,
    pub repeat: RepeatMode,
    pub version: u32,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize, TS)]
#[serde(rename_all = "lowercase")]
#[ts(export)]
pub enum PlayerStatus {
    #[default]
    Idle,
    Loading,
    Playing,
    Paused,
    Error,
}

#[derive(Debug, Clone, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct PlayerState {
    pub status: PlayerStatus,
    pub item: Option<QueueItem>,
    pub position_ms: u32,
    pub duration_ms: Option<u32>,
    pub volume: f32,
    pub muted: bool,
    /// Código de error cuando `status` es `error`.
    pub error: Option<String>,
}
