//! One sync against the server, which is one request: leave what changed here, bring what
//! changed elsewhere and merge it.

use std::collections::BTreeMap;
use std::sync::atomic::{AtomicBool, Ordering};

use super::client::{Client, Reply};
use super::group::Session;
use super::local::{exchange, fingerprint, load, prepare, save, Now, Outcome, Peer};
use super::state::Shared;
use super::watch::spend;
use crate::db::Db;
use crate::error::{AppError, AppResult};

/// Synced settings the running app has not picked up yet.
#[derive(Default)]
pub struct Pending(AtomicBool);

impl Pending {
    /// Whether they still have to be applied; stays true until `done`.
    pub fn needs(&self, arrived: bool) -> bool {
        self.0.fetch_or(arrived, Ordering::Relaxed) || arrived
    }

    pub fn done(&self) {
        self.0.store(false, Ordering::Relaxed);
    }
}

pub struct Round {
    pub outcome: Outcome,
    /// The group changed its secret; each box is for one linked phone.
    pub moved: Option<BTreeMap<String, String>>,
}

/// What this device would upload now, if the server does not have it yet.
pub async fn news(db: &Db, now: &Now) -> AppResult<Option<(Shared, String)>> {
    let now = now.clone();
    db.call(move |c| {
        let shared = prepare(c, &now)?;
        let print = fingerprint(&shared)?;
        Ok((load(c)?.sent != print).then_some((shared, print)))
    })
    .await
}

struct Turn<'a> {
    db: &'a Db,
    client: &'a Client,
    session: &'a Session,
    now: &'a Now,
    /// The user asked for it, or the app is closing.
    asked: bool,
}

impl Turn<'_> {
    async fn request(&self, upload: Option<(Shared, String)>) -> AppResult<Reply> {
        let (at, asked) = (self.now.at, self.asked);
        if self.client.resting(at) || !self.db.call(move |c| spend(c, at, asked)).await? {
            return Err(AppError::RateLimited);
        }
        let seen = self
            .db
            .call(|c| {
                let peers = load(c)?.peers;
                Ok(peers.into_iter().map(|(d, p)| (d, p.rev)).collect())
            })
            .await?;
        let (copy, print) = match upload {
            Some((shared, print)) => (Some(self.session.seal(&shared)?), Some(print)),
            None => (None, None),
        };
        let keys = &self.session.keys;
        let reply = self
            .client
            .exchange(keys, &self.session.device, &seen, copy, at)
            .await?;
        // Expired or removed there: the next one leaves it again.
        let sent = print.or_else(|| (reply.mine == 0).then(String::new));
        if let Some(sent) = sent {
            self.db
                .call(move |c| {
                    let mut local = load(c)?;
                    local.sent = sent;
                    save(c, &local)
                })
                .await?;
        }
        Ok(reply)
    }

    async fn merge(&self, reply: Reply) -> AppResult<Round> {
        let present: Vec<String> = reply.slots.iter().map(|s| s.device.clone()).collect();
        let mut remotes = Vec::new();
        let mut peers = Vec::new();
        for slot in reply.slots {
            let Some(data) = slot.data else { continue };
            match self.session.unseal::<Shared>(&slot.device, &data) {
                Ok(shared) => {
                    let peer = Peer {
                        rev: slot.rev,
                        name: shared.name.clone(),
                        resume: shared.resume.clone(),
                    };
                    peers.push((slot.device, peer));
                    remotes.push(shared);
                }
                Err(error) => tracing::warn!(code = error.code(), "unreadable device copy"),
            }
        }
        let moved = remotes
            .iter_mut()
            .find_map(|r| (!r.moved.is_empty()).then(|| std::mem::take(&mut r.moved)));
        let now = self.now.clone();
        let outcome = self
            .db
            .call(move |c| {
                let outcome = exchange(c, &remotes, &now)?;
                // After merging: if it stops in between, they are simply asked for again.
                let mut local = load(c)?;
                local.peers.extend(peers);
                let known = local.peers.len();
                local.peers.retain(|device, _| present.contains(device));
                // What it brought was only in its copy: this one leaves it now.
                if local.peers.len() < known {
                    local.sent.clear();
                }
                save(c, &local)?;
                Ok(outcome)
            })
            .await?;
        Ok(Round { outcome, moved })
    }
}

/// Network and database, without the player: also what the end-to-end test drives.
pub async fn round(
    db: &Db,
    client: &Client,
    session: &Session,
    now: &Now,
    asked: bool,
) -> AppResult<Round> {
    let turn = Turn {
        db,
        client,
        session,
        now,
        asked,
    };
    let joining = db.call(|c| Ok(load(c)?.shared.name.is_empty())).await?;
    // Joining reads before writing: what the others deleted must be known first.
    let upload = if joining { None } else { news(db, now).await? };
    let silent = upload.is_none();
    let reply = turn.request(upload).await?;
    let missing = reply.mine == 0;
    let mut done = turn.merge(reply).await?;
    if silent && missing && done.moved.is_none() {
        let reply = turn.request(news(db, now).await?).await?;
        let second = turn.merge(reply).await?;
        done.outcome.changed |= second.outcome.changed;
        done.outcome.settings.extend(second.outcome.settings);
        done.outcome.upload = second.outcome.upload;
        done.moved = second.moved;
    }
    Ok(done)
}
