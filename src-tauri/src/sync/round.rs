//! One round against the server: read the other devices and merge.

use std::collections::HashMap;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Mutex, PoisonError};

use super::client::Client;
use super::group::Session;
use super::local::{exchange, load, Now, Outcome};
use super::state::Shared;
use crate::db::Db;
use crate::error::AppResult;

/// The last copy read from each device, with its version on the server.
pub type Copies = Mutex<HashMap<String, ((u64, i64), Shared)>>;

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

/// Downloads only what changed. A device that fails does not stop the others.
async fn others(
    db: &Db,
    client: &Client,
    session: &Session,
    copies: &Copies,
) -> AppResult<(Vec<Shared>, bool)> {
    let held = || copies.lock().unwrap_or_else(PoisonError::into_inner);
    let mut remotes = Vec::new();
    let mut missing = None;
    let mut partial = false;
    for slot in client.devices(&session.keys).await? {
        if slot.device == session.device {
            continue;
        }
        let version = (slot.rev, slot.updated);
        let cached = held().get(&slot.device).cloned();
        if let Some((_, shared)) = cached.as_ref().filter(|c| c.0 == version && slot.rev > 0) {
            remotes.push(shared.clone());
            continue;
        }
        match client.get(&session.keys, &slot.device).await {
            Ok(Some(sealed)) => match session.unseal::<Shared>(&slot.device, &sealed) {
                Ok(shared) => {
                    held().insert(slot.device, (version, shared.clone()));
                    remotes.push(shared);
                }
                Err(error) => tracing::warn!(code = error.code(), "unreadable device copy"),
            },
            // Removed after it was listed.
            Ok(None) => {}
            Err(error) => {
                tracing::warn!(code = error.code(), "could not read a device");
                partial = true;
                match cached {
                    Some((_, shared)) => remotes.push(shared),
                    None => missing = Some(error),
                }
            }
        }
    }
    // Joining without every copy could bring back what another device deleted.
    if let Some(error) = missing {
        if db.call(|c| Ok(load(c)?.shared.name.is_empty())).await? {
            return Err(error);
        }
    }
    Ok((remotes, partial))
}

/// Network and database, without the player: also what the end-to-end test drives.
pub async fn round(
    db: &Db,
    client: &Client,
    session: &Session,
    copies: &Copies,
    now: Now,
) -> AppResult<(Outcome, Vec<Shared>, bool)> {
    let (remotes, partial) = others(db, client, session, copies).await?;
    let theirs = remotes.clone();
    let outcome = db.call(move |c| exchange(c, &theirs, now)).await?;
    Ok((outcome, remotes, partial))
}

#[cfg(test)]
mod tests {
    use super::Pending;

    #[test]
    fn settings_that_failed_to_apply_are_retried_until_they_are() {
        let pending = Pending::default();
        assert!(!pending.needs(false));
        assert!(pending.needs(true));
        assert!(pending.needs(false), "not applied yet: again next round");
        pending.done();
        assert!(!pending.needs(false));
    }
}
