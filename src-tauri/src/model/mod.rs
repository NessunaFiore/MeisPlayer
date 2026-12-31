//! Tipos compartidos con el frontend (exportados con ts-rs).

mod download;
mod lyrics;
mod page;
mod player;
mod profile;
mod settings;
mod track;

pub use download::{
    AudioFormat, Batch, DownloadOptions, DownloadRecord, Job, JobStatus, ListRef, Origin, Song,
    SpotifyMode, SpotifyStatus,
};
pub use lyrics::{LyricLine, LyricsDoc, LyricsSource};
pub use page::{Collection, CollectionKind, Entry, Page, PageChunk, Section};
pub use player::{PlayerState, PlayerStatus, QueueItem, QueueSnapshot, RepeatMode};
pub use profile::Profile;
#[cfg(test)]
pub use settings::ThemeId;
pub use settings::{Language, Settings, SettingsPatch, Skin};
pub use track::{Track, TrackRef};
