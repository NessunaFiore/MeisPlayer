//! Runs a round: read the others, merge, upload this device's copy.

use std::sync::Arc;
use std::sync::{Mutex, MutexGuard, PoisonError};
use std::time::{SystemTime, UNIX_EPOCH};

use serde::Serialize;
use serde_json::Value;
use ts_rs::TS;

use super::client::Client;
use super::group::{Group, Session};
use super::local::{forget, Now};
use super::offer::{dismiss, key, offer};
use super::round::{round, Copies, Pending};
use super::state::{Resume, Shared};
use crate::db::Db;
use crate::error::AppResult;
use crate::model::{PlayerStatus, Track};
use crate::player::{Controller, PlayerService};

/// Songs carried to continue elsewhere.
const AHEAD: usize = 50;

#[derive(Debug, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct SyncStatus {
    pub linked: bool,
    pub synced: bool,
    pub failed: bool,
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

#[derive(Default)]
struct Seen {
    offer: Option<(String, Resume)>,
    synced: bool,
    failed: bool,
    /// The offer answered while a round was in flight.
    answered: Option<String>,
    /// What the server has from this device.
    sent: Option<Shared>,
}

pub struct Engine {
    db: Db,
    player: Arc<PlayerService>,
    client: Client,
    group: Mutex<Group>,
    running: tokio::sync::Mutex<()>,
    seen: Mutex<Seen>,
    copies: Copies,
    pub settings: Pending,
}

fn lock<T>(mutex: &Mutex<T>) -> MutexGuard<'_, T> {
    mutex.lock().unwrap_or_else(PoisonError::into_inner)
}

fn now_ms() -> i64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |d| i64::try_from(d.as_millis()).unwrap_or(i64::MAX))
}

fn playing(controller: &Controller) -> Option<(Vec<Track>, u32)> {
    if !controller.started() {
        return None;
    }
    let current = controller.state().item?;
    let queue = controller.snapshot();
    let after = queue
        .upcoming_ids
        .iter()
        .filter_map(|id| queue.items.iter().find(|i| i.item_id == *id));
    let tracks = std::iter::once(&current).chain(after).take(AHEAD);
    Some((
        tracks.map(|i| i.track.clone()).collect(),
        controller.position().0,
    ))
}

impl Engine {
    pub fn new(db: Db, player: Arc<PlayerService>, http: reqwest::Client, group: Group) -> Self {
        Self {
            db,
            player,
            client: Client::new(http),
            group: Mutex::new(group),
            running: tokio::sync::Mutex::new(()),
            seen: Mutex::new(Seen::default()),
            copies: Copies::default(),
            settings: Pending::default(),
        }
    }

    pub fn status(&self) -> SyncStatus {
        let seen = lock(&self.seen);
        SyncStatus {
            linked: lock(&self.group).linked(),
            synced: seen.synced,
            failed: seen.failed,
        }
    }

    pub fn link(&self) -> AppResult<String> {
        lock(&self.group).link()
    }

    pub async fn create(&self) -> AppResult<()> {
        let _busy = self.running.lock().await;
        lock(&self.group).create()?;
        self.fresh().await
    }

    pub async fn join(&self, link: &str) -> AppResult<()> {
        let _busy = self.running.lock().await;
        lock(&self.group).join(link)?;
        self.fresh().await
    }

    pub async fn leave(&self) -> AppResult<()> {
        let _busy = self.running.lock().await;
        let session = lock(&self.group).session();
        if let Ok(session) = session {
            // Best effort: an unused vault expires on its own.
            if let Err(error) = self.client.delete(&session.keys, &session.device).await {
                tracing::warn!(
                    code = error.code(),
                    "could not remove this device from the server"
                );
            }
        }
        lock(&self.group).leave()?;
        self.fresh().await
    }

    async fn fresh(&self) -> AppResult<()> {
        *lock(&self.seen) = Seen::default();
        lock(&self.copies).clear();
        self.db.call(forget).await
    }

    /// Returns what changed here, or `None` when this device is not in a group.
    pub async fn run(&self) -> AppResult<Option<(bool, Vec<(String, Value)>)>> {
        let _busy = self.running.lock().await;
        let session = lock(&self.group).session();
        let Ok(session) = session else {
            return Ok(None);
        };
        let done = self.sync(&session).await;
        if done.is_err() {
            lock(&self.seen).failed = true;
        }
        done.map(Some)
    }

    async fn sync(&self, session: &Session) -> AppResult<(bool, Vec<(String, Value)>)> {
        let now = Now {
            name: std::env::var("COMPUTERNAME").unwrap_or_else(|_| "PC".to_owned()),
            resume: self.player.read(playing),
            playing: self
                .player
                .read(|c| c.state().status == PlayerStatus::Playing),
            at: now_ms(),
        };
        lock(&self.seen).answered = None;
        let (outcome, remotes, partial) =
            round(&self.db, &self.client, session, &self.copies, now).await?;
        let shown = self.db.call(move |c| offer(c, &remotes)).await?;
        let unchanged = {
            let mut seen = lock(&self.seen);
            // Answered while this round was reading: it must not come back.
            let answered = seen.answered.clone();
            seen.offer = shown.filter(|(d, r)| answered != Some(key(d, r)));
            seen.sent.as_ref() == Some(&outcome.upload)
        };
        let uploaded = if unchanged {
            Ok(())
        } else {
            self.upload(session, outcome.upload).await
        };
        // What already arrived is kept and applied even if the upload failed.
        let mut seen = lock(&self.seen);
        seen.failed = uploaded.is_err() || partial;
        seen.synced |= uploaded.is_ok();
        if let Err(error) = uploaded {
            tracing::warn!(code = error.code(), "could not upload");
        }
        Ok((outcome.changed, outcome.settings))
    }

    async fn upload(&self, session: &Session, shared: Shared) -> AppResult<()> {
        let sealed = session.seal(&shared)?;
        self.client
            .put(&session.keys, &session.device, sealed)
            .await?;
        lock(&self.seen).sent = Some(shared);
        Ok(())
    }

    pub fn offer(&self) -> Option<ResumeOffer> {
        let seen = lock(&self.seen);
        let (device, resume) = seen.offer.as_ref()?;
        let first = resume.tracks.first()?;
        Some(ResumeOffer {
            device: device.clone(),
            title: first.title.clone(),
            artist: first.artist_line(),
            position_ms: resume.position_ms,
        })
    }

    /// Continues what the offer shows; `play` false only dismisses it.
    pub async fn answer(&self, play: bool) -> AppResult<()> {
        let shown = {
            let mut seen = lock(&self.seen);
            let shown = seen.offer.take();
            // Answering twice must not forget what the first answer was.
            if let Some((device, resume)) = &shown {
                seen.answered = Some(key(device, resume));
            }
            shown
        };
        let Some((device, resume)) = shown else {
            return Ok(());
        };
        let (answered, at) = (key(&device, &resume), resume.at);
        if play {
            self.player
                .apply(|c| c.take_over(resume.tracks, resume.position_ms, true));
        }
        let now = now_ms();
        self.db.call(move |c| dismiss(c, &answered, at, now)).await
    }
}

#[cfg(test)]
#[path = "engine_tests.rs"]
mod tests;
