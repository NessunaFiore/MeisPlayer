//! Las listas guardadas son las mismas en el PC y en los teléfonos vinculados.
//!
//! El PC compara y decide; el teléfono cuenta lo que tiene y aplica lo que se le pide. Solo
//! viajan los datos de las canciones, y nunca se toca un archivo de música.

mod confirm;
mod merge;
mod session;
mod store;
#[cfg(test)]
mod tests;
mod twin;

use std::collections::{HashMap, HashSet, VecDeque};
use std::sync::{Arc, Mutex, PoisonError};
use std::time::Duration;

use tokio::sync::Notify;

use self::session::Session;
pub use self::store::forget;
use self::store::{PcList, Row};
use super::hub::Hub;
use super::protocol::{ListInfo, Message};
use super::tracks::Finder;
use crate::downloader::SavedFiles;
use crate::error::AppResult;
use crate::events::EventSink;

/// Entre mensajes, para no llenar la conexión.
const PACE: Duration = Duration::from_millis(20);
const LOOK_EVERY: Duration = Duration::from_secs(2);

pub struct ListSync {
    queue: Mutex<VecDeque<(String, Message)>>,
    wake: Notify,
    finder: Finder,
    saved: Arc<SavedFiles>,
    sink: Arc<dyn EventSink>,
}

impl ListSync {
    pub fn new(finder: Finder, saved: Arc<SavedFiles>, sink: Arc<dyn EventSink>) -> Self {
        Self {
            queue: Mutex::default(),
            wake: Notify::new(),
            finder,
            saved,
            sink,
        }
    }

    pub(super) fn push(&self, device: &str, message: Message) {
        let mut queue = self.queue.lock().unwrap_or_else(PoisonError::into_inner);
        queue.push_back((device.to_owned(), message));
        drop(queue);
        self.wake.notify_one();
    }

    fn take(&self) -> VecDeque<(String, Message)> {
        std::mem::take(&mut *self.queue.lock().unwrap_or_else(PoisonError::into_inner))
    }
}

/// Parejas nuevas: Favoritos con Favoritos, luego por origen y por nombre.
fn matches(pc: &PcList, phone: &ListInfo) -> bool {
    if pc.favorites || phone.favorites {
        return pc.favorites && phone.favorites;
    }
    let same_source = pc.source.is_some() && pc.source == phone.source;
    same_source || pc.name.trim().to_lowercase() == phone.name.trim().to_lowercase()
}

impl Hub {
    pub(super) async fn keep_lists_equal(self: Arc<Self>) {
        let mut sessions: HashMap<String, Session> = HashMap::new();
        let mut seen = -1;
        loop {
            tokio::select! {
                () = self.sync.wake.notified() => {}
                () = tokio::time::sleep(LOOK_EVERY) => {}
            }
            for (device, message) in self.sync.take() {
                let session = sessions.entry(device.clone()).or_default();
                if let Err(error) = self.sync.hear(&device, session, message).await {
                    tracing::warn!(%error, "no se pudo leer una lista del teléfono");
                }
            }
            let online = self.online();
            sessions.retain(|device, _| online.contains(device));
            if sessions.is_empty() {
                continue;
            }
            let changes = self
                .finder
                .db
                .call(|c| Ok(c.query_row("SELECT total_changes()", [], |r| r.get::<_, i64>(0))?));
            let changes = changes.await.unwrap_or(seen);
            for (device, session) in &mut sessions {
                session.tick();
                if !std::mem::take(&mut session.dirty) && changes == seen {
                    continue;
                }
                if let Err(error) = self.sync.reconcile(device, session).await {
                    tracing::warn!(%error, "no se pudieron igualar las listas");
                }
                for message in std::mem::take(&mut session.out) {
                    // Si se cortó, la próxima conexión empieza de nuevo.
                    if self.send(device, message).is_err() {
                        break;
                    }
                    tokio::time::sleep(PACE).await;
                }
            }
            seen = changes;
        }
    }

    fn online(&self) -> HashSet<String> {
        let inner = self.lock();
        let links = inner.links.iter().filter(|l| l.active() && l.open());
        links.map(|l| l.device.clone()).collect()
    }
}

impl ListSync {
    async fn hear(&self, device: &str, session: &mut Session, message: Message) -> AppResult<()> {
        match message {
            Message::ListIndex { first, lists } => session.set_index(first, lists),
            Message::ListTracks {
                id,
                digest,
                last,
                tracks,
                keys,
            } => session.add_part(id, digest, last, tracks, keys),
            Message::ListApplied {
                token,
                id,
                before,
                digest,
                keys,
            } => {
                let Some(flight) = session.flight.take_if(|f| f.list == token) else {
                    return Ok(());
                };
                session.dirty = true;
                if id == 0
                    || keys.len() != flight.added.len()
                    || keys.iter().flatten().any(String::is_empty)
                {
                    session.hold(token);
                }
                if id != 0 {
                    session.settled(id, &flight.name, &digest);
                }
                self.confirm(device, flight, id, before, digest, keys)
                    .await?;
            }
            _ => {}
        }
        Ok(())
    }

    /// Una pasada por todas las listas. Lo que falte sigue cuando conteste el teléfono.
    async fn reconcile(&self, device: &str, session: &mut Session) -> AppResult<()> {
        if session.index.is_empty() {
            return Ok(());
        }
        let owner = device.to_owned();
        let (lists, rows) = self
            .finder
            .db
            .call(move |c| Ok((store::pc_lists(c)?, store::rows(c, &owner)?)))
            .await?;
        let index = session.index.clone();
        let mut want = Vec::new();
        for row in &rows {
            let here = lists.iter().find(|l| l.id == row.pc_list);
            let there = index.iter().find(|l| l.id == row.phone_list);
            match (here, there) {
                (Some(list), Some(info)) => {
                    self.review(device, session, list, info, row, &mut want)
                        .await?;
                }
                (Some(list), None) => self.gone(device, row, !list.favorites).await?,
                (None, Some(info)) => {
                    if session.dropping.insert(info.id) {
                        session.out.push(Message::ListDrop { id: info.id });
                    }
                }
                (None, None) => self.gone(device, row, false).await?,
            }
        }
        let mut single: Vec<&PcList> = lists
            .iter()
            .filter(|l| !rows.iter().any(|r| r.pc_list == l.id))
            .collect();
        for info in index
            .iter()
            .filter(|i| !rows.iter().any(|r| r.phone_list == i.id))
        {
            let twin = single.iter().position(|list| matches(list, info));
            let twin = twin.map(|at| single.remove(at));
            self.pair_up(device, info, twin.map(|l| l.id)).await?;
            session.dirty = true;
        }
        for list in single {
            if session.flight.is_some() {
                break;
            }
            if !session.held(list.id) {
                self.equalize(device, session, list, None, None).await?;
            }
        }
        if !want.is_empty() {
            session.out.push(Message::ListWant { ids: want });
        }
        Ok(())
    }

    async fn review(
        &self,
        device: &str,
        session: &mut Session,
        list: &PcList,
        info: &ListInfo,
        row: &Row,
        want: &mut Vec<i64>,
    ) -> AppResult<()> {
        let changed = info.digest != row.phone_digest;
        if (!changed && list.digest() == row.pc_digest) || session.held(list.id) {
            return Ok(());
        }
        if self.awaits_name(session, list, info, row).await? {
            return Ok(());
        }
        let known = session
            .fresh
            .get(&info.id)
            .is_some_and(|f| f.digest == info.digest);
        if changed && !known {
            let asked = session.asked.insert(info.id, info.digest.clone());
            if asked.as_ref() != Some(&info.digest) {
                want.push(info.id);
            }
            return Ok(());
        }
        if session.flight.is_some() {
            return Ok(());
        }
        let fresh = changed
            .then(|| session.fresh.get(&info.id).cloned())
            .flatten();
        self.equalize(device, session, list, Some((info, row)), fresh)
            .await
    }

    /// La lista ya no está en el teléfono: se borra también aquí.
    async fn gone(&self, device: &str, row: &Row, delete: bool) -> AppResult<()> {
        let (device, list) = (device.to_owned(), row.pc_list);
        self.finder
            .db
            .call(move |c| {
                if delete {
                    crate::library::playlists::delete(c, list)?;
                }
                store::remove_row(c, &device, list)
            })
            .await?;
        self.refresh_lists();
        Ok(())
    }

    async fn pair_up(&self, device: &str, info: &ListInfo, twin: Option<u32>) -> AppResult<()> {
        let (device, info) = (device.to_owned(), info.clone());
        self.finder
            .db
            .call(move |c| {
                let list = match twin {
                    Some(id) => id,
                    None => store::create(c, &info.name, info.source.as_deref())?,
                };
                let row = Row {
                    pc_list: list,
                    phone_list: info.id,
                    name: info.name,
                    ..Row::default()
                };
                store::save_row(c, &device, &row)
            })
            .await
    }

    fn refresh_lists(&self) {
        self.sink
            .emit("library://playlists", serde_json::Value::Null);
    }
}
