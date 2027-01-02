//! What the interface knows about syncing.

use serde::Serialize;
use serde_json::Value;
use ts_rs::TS;

use super::local::Local;
use super::stamp::{Choice, Conflict, Kind};
use super::state::Resume;

#[derive(Debug, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct SyncStatus {
    pub linked: bool,
    pub synced: bool,
    pub failed: bool,
    /// The automatic ones of the day are used up.
    pub spent: bool,
    /// The group changed its key: this computer has to join again.
    pub moved: bool,
}

#[derive(Debug, Clone, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct ResumeOffer {
    pub device: String,
    pub title: String,
    pub artist: String,
    pub position_ms: u32,
}

impl ResumeOffer {
    pub fn of(device: &str, resume: &Resume) -> Option<Self> {
        let first = resume.tracks.first()?;
        Some(Self {
            device: device.to_owned(),
            title: first.title.clone(),
            artist: first.artist_line(),
            position_ms: resume.position_ms,
        })
    }
}

#[derive(Debug, Clone, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct SyncOption {
    /// A name or the value of a setting; for a song, whether it stays.
    pub value: String,
    pub device: String,
    #[ts(type = "number")]
    pub at: i64,
}

#[derive(Debug, Clone, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct SyncConflict {
    pub id: String,
    /// "name", "song" or "setting".
    pub kind: String,
    /// The list, when there is one. Empty for favorites.
    pub list: String,
    /// Title of the song or name of the setting.
    pub subject: String,
    /// The recommended one, the latest, goes first.
    pub options: Vec<SyncOption>,
}

pub fn clashes(local: &Local) -> Vec<SyncConflict> {
    local.conflicts.iter().map(|c| clash(local, c)).collect()
}

fn clash(local: &Local, conflict: &Conflict) -> SyncConflict {
    let list = local.shared.lists.get(&conflict.list);
    let option = |choice: &Choice| SyncOption {
        value: match &choice.value {
            Value::String(text) => text.clone(),
            other => other.to_string(),
        },
        device: local
            .shared
            .devices
            .get(&choice.by)
            .cloned()
            .unwrap_or_default(),
        at: choice.at,
    };
    let track = list
        .and_then(|l| l.items.get(&conflict.id))
        .and_then(|i| i.track.as_ref());
    SyncConflict {
        id: conflict.key(),
        kind: match conflict.kind {
            Kind::Name => "name",
            Kind::Song => "song",
            Kind::Setting => "setting",
        }
        .to_owned(),
        list: list.map(|l| l.name.clone()).unwrap_or_default(),
        subject: track.map_or_else(|| conflict.id.clone(), |t| t.title.clone()),
        options: conflict.options.iter().map(option).collect(),
    }
}
