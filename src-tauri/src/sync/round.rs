//! One sync against the server, which is one request: leave what changed here, bring what
//! changed elsewhere and merge it.

use std::collections::BTreeMap;
use std::sync::atomic::{AtomicBool, Ordering};

use super::client::{Client, Reply};
use super::group::Session;
use super::local::{exchange, fingerprint, load, prepare, save, Now, Outcome, Peer};
use super::state::Shared;
use super::watch::{self, spend};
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
    /// Fingerprint of the lists just before merging and just after.
    before: String,
    pub after: String,
    /// Requests made today.
    pub spent: u32,
    /// Something changed here after the copy was made.
    pub missed: bool,
    /// The library does not fit in a copy: nothing of this device gets out.
    pub too_big: bool,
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

/// Whether something of this device would be lost if it went away now.
pub async fn unsent(db: &Db, now: &Now) -> AppResult<bool> {
    let now = now.clone();
    db.call(move |c| {
        let print = fingerprint(&prepare(c, &now)?)?;
        let local = load(c)?;
        Ok(![local.sent, local.settled].contains(&print))
    })
    .await
}

/// The server takes up to this much; a longer one would be refused every time.
const LARGEST: usize = 1_000_000;

/// The history is the first thing to stay behind when a library is huge.
/// `None` if not even the lists fit: then this device only receives.
fn fitting(session: &Session, mut shared: Shared) -> AppResult<Option<String>> {
    let whole = session.seal(&shared)?;
    if whole.len() <= LARGEST {
        return Ok(Some(whole));
    }
    shared.plays.clear();
    shared.skips.clear();
    let lists = session.seal(&shared)?;
    Ok((lists.len() <= LARGEST).then_some(lists))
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
    async fn request(&self, upload: Option<(Shared, String)>) -> AppResult<(Reply, bool)> {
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
            Some((shared, print)) => (fitting(self.session, shared)?, Some(print)),
            None => (None, None),
        };
        let too_big = print.is_some() && copy.is_none();
        let print = print.filter(|_| !too_big);
        let keys = &self.session.keys;
        let reply = self
            .client
            .exchange(keys, &self.session.device, &seen, copy, at)
            .await;
        if reply.is_err() && self.client.resting(at) {
            let rest = self.client.rest();
            self.db
                .call(move |c| {
                    let mut local = load(c)?;
                    local.rest = rest;
                    save(c, &local)
                })
                .await?;
        }
        let reply = reply?;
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
        Ok((reply, too_big))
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
        let (outcome, before, after, spent) = self
            .db
            .call(move |c| {
                let before = watch::fingerprint(c)?;
                let outcome = exchange(c, &remotes, &now)?;
                // After merging: if it stops in between, they are simply asked for again.
                let mut local = load(c)?;
                local.peers.extend(peers);
                let known = local.peers.len();
                local.peers.retain(|device, _| present.contains(device));
                // What it brought was only in its copy: this one leaves it now.
                if local.peers.len() < known {
                    local.unsend();
                }
                local.last = now.at;
                local.lists = watch::fingerprint(c)?;
                save(c, &local)?;
                Ok((outcome, before, local.lists, local.spent.1))
            })
            .await?;
        Ok(Round {
            outcome,
            moved,
            before,
            after,
            spent,
            missed: false,
            too_big: false,
        })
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
    let joining = db.call(|c| Ok(!load(c)?.active)).await?;
    let start = db.call(watch::fingerprint).await?;
    // Joining reads before writing: what the others deleted must be known first.
    let upload = if joining { None } else { news(db, now).await? };
    let silent = upload.is_none();
    let (reply, too_big) = turn.request(upload).await?;
    let missing = reply.mine == 0;
    let mut done = turn.merge(reply).await?;
    done.missed = done.before != start;
    done.too_big = too_big;
    if silent && missing && done.moved.is_none() {
        let (reply, too_big) = turn.request(news(db, now).await?).await?;
        let second = turn.merge(reply).await?;
        done.outcome.changed |= second.outcome.changed;
        done.outcome.settings.extend(second.outcome.settings);
        done.outcome.upload = second.outcome.upload;
        done.moved = second.moved;
        done.too_big = too_big;
        // The second copy already had what the first one missed.
        done.missed = second.before != done.after;
        done.after = second.after;
        done.spent = second.spent;
    }
    Ok(done)
}
