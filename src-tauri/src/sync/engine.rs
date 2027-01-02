//! Keeps this device in step with its group and with what the player holds.

use std::collections::BTreeMap;
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};
use std::time::{SystemTime, UNIX_EPOCH};

use super::client::Client;
use super::farewell::tell;
use super::group::{Group, Session};
use super::heard::playing;
use super::local::{choose, load, save, set_aside, start_over, Now, Outcome};
use super::offer::{dismiss, key, offer};
use super::round::{round, unsent, Pending};
use super::state::Resume;
use super::view::{clashes, ResumeOffer, SyncConflict, SyncStatus};
use super::watch::{fingerprint, used_up, Watch};
use crate::db::Db;
use crate::error::AppResult;
use crate::model::PlayerStatus;
use crate::player::PlayerService;

#[derive(Default)]
struct Seen {
    offer: Option<(String, Resume)>,
    synced: bool,
    failed: bool,
    /// Nothing else goes by itself today.
    spent: bool,
    /// The group changed its key and this device was not given the new one.
    moved: bool,
    /// The offer answered while a round was in flight.
    answered: Option<String>,
}

pub struct Engine {
    db: Db,
    player: Arc<PlayerService>,
    client: Client,
    group: Mutex<Group>,
    running: tokio::sync::Mutex<()>,
    seen: Mutex<Seen>,
    watch: Mutex<Watch>,
    pub settings: Pending,
}

pub(super) fn lock<T>(mutex: &Mutex<T>) -> MutexGuard<'_, T> {
    mutex.lock().unwrap_or_else(PoisonError::into_inner)
}

pub(super) fn now_ms() -> i64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |d| i64::try_from(d.as_millis()).unwrap_or(i64::MAX))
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
            watch: Mutex::new(Watch::default()),
            settings: Pending::default(),
        }
    }

    pub fn status(&self) -> SyncStatus {
        let linked = lock(&self.group).linked();
        let seen = lock(&self.seen);
        SyncStatus {
            linked,
            synced: seen.synced,
            failed: seen.failed,
            spent: seen.spent,
            moved: seen.moved,
        }
    }

    pub fn link(&self) -> AppResult<String> {
        lock(&self.group).link()
    }

    pub async fn create(&self) -> AppResult<()> {
        let _busy = self.running.lock().await;
        lock(&self.group).create()?;
        *lock(&self.seen) = Seen::default();
        self.db.call(start_over).await
    }

    pub async fn join(&self, link: &str) -> AppResult<()> {
        let _busy = self.running.lock().await;
        lock(&self.group).join(link)?;
        self.fresh().await
    }

    pub async fn leave(&self) -> AppResult<()> {
        let _busy = self.running.lock().await;
        self.part().await
    }

    async fn part(&self) -> AppResult<()> {
        let session = lock(&self.group).session();
        if let Ok(session) = session {
            self.erase(&session, &session.device).await;
        }
        lock(&self.group).leave()?;
        self.fresh().await
    }

    /// Best effort: an unused mailbox expires on its own.
    async fn erase(&self, session: &Session, device: &str) {
        if let Err(error) = self.client.delete(&session.keys, device, now_ms()).await {
            tracing::warn!(
                code = error.code(),
                "could not remove a copy from the server"
            );
        }
    }

    async fn fresh(&self) -> AppResult<()> {
        *lock(&self.seen) = Seen::default();
        self.db.call(set_aside).await
    }

    /// A device was removed: the group moves to a new key. `boxes` seals it for those who stay.
    /// What was agreed so far is kept; only the mailbox is another one.
    pub async fn renew(
        &self,
        boxes: impl FnOnce(&str) -> BTreeMap<String, String>,
    ) -> AppResult<()> {
        let _busy = self.running.lock().await;
        let old = lock(&self.group).session();
        let Ok(old) = old else { return Ok(()) };
        // The last thing the others left in the old one is not lost.
        if let Err(error) = round(&self.db, &self.client, &old, &self.now(&old), true).await {
            tracing::warn!(
                code = error.code(),
                "could not read the mailbox before moving"
            );
        }
        lock(&self.group).renew(boxes)?;
        self.db
            .call(|c| {
                let mut local = load(c)?;
                local.unsend();
                local.peers.clear();
                save(c, &local)
            })
            .await?;
        let told = tell(&self.db, &self.group, &self.client).await;
        // Who comes back must find what was agreed in the new one.
        lock(&self.watch).soon(now_ms());
        told
    }

    fn now(&self, session: &Session) -> Now {
        Now {
            device: session.short().to_owned(),
            name: std::env::var("COMPUTERNAME").unwrap_or_else(|_| "PC".to_owned()),
            resume: self.player.read(playing),
            playing: self.sounding(),
            at: now_ms(),
        }
    }

    fn sounding(&self) -> bool {
        self.player
            .read(|c| c.state().status == PlayerStatus::Playing)
    }

    /// In a group, and with a theme that may use the internet.
    fn may(&self) -> bool {
        lock(&self.group).linked() && !crate::net::closed()
    }

    /// The app starts. Whether to sync already: not if it was closed seconds ago.
    pub async fn begin(&self) -> AppResult<bool> {
        let local = self.db.call(|c| load(c)).await?;
        let mut watch = lock(&self.watch);
        watch.restore(local.last, now_ms(), local.lists);
        let owed = lock(&self.group).owed().is_some();
        Ok(owed || watch.started(now_ms()))
    }

    /// Whether it is time to sync. Only looks at this device.
    pub async fn due(&self) -> AppResult<bool> {
        if !self.may() {
            return Ok(false);
        }
        let lists = self.db.call(fingerprint).await?;
        Ok(lock(&self.watch).look(now_ms(), &lists, self.sounding()))
    }

    pub fn opened(&self) -> bool {
        self.may() && lock(&self.watch).opened(now_ms())
    }

    /// Before closing: only if the server does not have the latest from here.
    pub async fn unsent(&self) -> bool {
        if !self.may() {
            return false;
        }
        let session = lock(&self.group).session();
        let Ok(session) = session else { return false };
        let now = self.now(&session);
        unsent(&self.db, &now).await.unwrap_or(false)
    }

    /// Returns what changed here, or `None` when this device is not in a group.
    /// `asked`: by the user or by closing, which may go over the automatic allowance.
    pub async fn run(&self, asked: bool) -> AppResult<Option<Outcome>> {
        let _busy = self.running.lock().await;
        // Also after leaving: the old one is still open to the device that was removed.
        if let Err(error) = tell(&self.db, &self.group, &self.client).await {
            tracing::warn!(code = error.code(), "the old mailbox does not know yet");
        }
        let session = lock(&self.group).session();
        let Ok(session) = session else {
            return Ok(None);
        };
        let done = self.sync(&session, asked).await;
        if done.is_err() {
            let (lists, spent) = self.db.call(|c| Ok((fingerprint(c)?, used_up(c)?))).await?;
            lock(&self.watch).failed(now_ms(), lists);
            let mut seen = lock(&self.seen);
            (seen.failed, seen.spent) = (!spent, spent);
        }
        done.map(Some)
    }

    async fn sync(&self, session: &Session, asked: bool) -> AppResult<Outcome> {
        lock(&self.seen).answered = None;
        let now = self.now(session);
        let done = round(&self.db, &self.client, session, &now, asked).await?;
        lock(&self.watch).merged(now_ms(), done.after, done.missed, done.spent);
        if done.moved.is_some() {
            // Only linked phones get the new key by themselves.
            self.part().await?;
            lock(&self.seen).moved = true;
            return Ok(done.outcome);
        }
        let shown = self.db.call(offer).await?;
        let mut seen = lock(&self.seen);
        // Answered while this round was reading: it must not come back.
        let answered = seen.answered.clone();
        seen.offer = shown.filter(|(d, r)| answered != Some(key(d, r)));
        seen.synced = true;
        (seen.failed, seen.spent) = (done.too_big, false);
        Ok(done.outcome)
    }

    pub fn offer(&self) -> Option<ResumeOffer> {
        let seen = lock(&self.seen);
        let (device, resume) = seen.offer.as_ref()?;
        ResumeOffer::of(device, resume)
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

    pub async fn conflicts(&self) -> AppResult<Vec<SyncConflict>> {
        self.db.call(|c| Ok(clashes(&load(c)?))).await
    }

    pub async fn choose(&self, conflict: String, option: usize) -> AppResult<Outcome> {
        let _busy = self.running.lock().await;
        let session = lock(&self.group).session()?;
        let now = self.now(&session);
        self.db
            .call(move |c| choose(c, &conflict, option, &now))
            .await
    }
}

#[cfg(test)]
#[path = "engine_tests.rs"]
mod tests;
