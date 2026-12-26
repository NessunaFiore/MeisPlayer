//! La party vista desde el anfitrión: abrirla, cerrarla y atender lo que piden.

use std::collections::HashMap;
use std::path::PathBuf;
use std::sync::{Arc, Mutex, PoisonError};
use std::time::Duration;

use serde::Serialize;
use tokio::sync::Semaphore;
use tokio::task::JoinHandle;
use ts_rs::TS;

use super::room::Room;
use super::server;
use crate::error::{AppError, AppResult};
use crate::events::EventSink;
use crate::innertube::Client;
use crate::link::{local_address, random_code, web_qr, Hub};
use crate::model::Track;
use crate::player::{Controller, Effect, PlayerService, Refusal};

/// Búsquedas a la vez entre todos los invitados.
const SEARCHES: usize = 3;
const SWEEP: Duration = Duration::from_secs(5);

#[derive(Debug, Clone, Default, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct PartyStatus {
    /// Dirección de la página; vacía si no hay party.
    pub url: Option<String>,
    /// La misma en QR: filas de unos y ceros.
    pub qr: Option<Vec<String>>,
    /// Nombres; vacío si alguien no lo puso.
    pub guests: Vec<String>,
    /// Elemento de la cola y quién lo pidió.
    pub by: HashMap<String, String>,
}

struct Open {
    token: String,
    url: String,
    room: Room,
    tasks: Vec<JoinHandle<()>>,
}

pub struct Party {
    open: Mutex<Option<Open>>,
    /// Evita que dos toques seguidos abran dos parties.
    switching: tokio::sync::Mutex<()>,
    searches: Semaphore,
    client: Arc<Client>,
    pub(super) covers: PathBuf,
    pub(super) player: Arc<PlayerService>,
    link: Arc<Hub>,
    sink: Arc<dyn EventSink>,
}

impl Party {
    pub fn new(
        client: Arc<Client>,
        covers: PathBuf,
        player: Arc<PlayerService>,
        link: Arc<Hub>,
        sink: Arc<dyn EventSink>,
    ) -> Arc<Self> {
        Arc::new(Self {
            open: Mutex::new(None),
            switching: tokio::sync::Mutex::new(()),
            searches: Semaphore::new(SEARCHES),
            client,
            covers,
            player,
            link,
            sink,
        })
    }

    fn lock(&self) -> std::sync::MutexGuard<'_, Option<Open>> {
        self.open.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn host_name(&self) -> &str {
        self.link.name()
    }

    pub async fn start(self: &Arc<Self>) -> AppResult<()> {
        let _turn = self.switching.lock().await;
        if self.lock().is_some() {
            return Ok(());
        }
        let ip = local_address().await.ok_or(AppError::NotFound)?;
        let listener = server::bind().await?;
        let port = listener.local_addr()?.port();
        let token = random_code::<10>()?;
        let url = format!("http://{ip}:{port}/p/{token}");
        // En aleatorio, mover canciones no cambiaría lo que suena.
        self.player
            .apply(|c| c.edit(|queue| queue.set_shuffle(false)));
        let party = self.clone();
        *self.lock() = Some(Open {
            token,
            url: url.clone(),
            room: Room::default(),
            tasks: vec![
                tokio::spawn(server::serve(listener, self.clone())),
                tokio::spawn(async move {
                    loop {
                        tokio::time::sleep(SWEEP).await;
                        let gone = party.lock().as_mut().is_some_and(|o| o.room.sweep());
                        if gone {
                            party.notify();
                        }
                    }
                }),
            ],
        });
        self.link.set_party(Some(url));
        self.notify();
        Ok(())
    }

    pub fn stop(&self) {
        let Some(open) = self.lock().take() else {
            return;
        };
        open.tasks.iter().for_each(JoinHandle::abort);
        self.link.set_party(None);
        self.notify();
    }

    pub fn status(&self) -> PartyStatus {
        self.lock()
            .as_ref()
            .map_or_else(PartyStatus::default, |open| PartyStatus {
                url: Some(open.url.clone()),
                qr: web_qr(&open.url),
                guests: open.room.names(),
                by: open.room.by.clone(),
            })
    }

    fn notify(&self) {
        match serde_json::to_value(self.status()) {
            Ok(value) => self.sink.emit("party://changed", value),
            Err(error) => tracing::error!(%error, "party no serializable"),
        }
    }

    /// Trabaja con la party solo si la clave de la dirección es la suya.
    pub(super) fn enter<T>(&self, token: &str, work: impl FnOnce(&mut Room) -> T) -> Option<T> {
        self.lock()
            .as_mut()
            .filter(|open| open.token == token)
            .map(|open| work(&mut open.room))
    }

    pub(super) fn greet(&self, token: &str, id: &str, name: &str) -> Option<()> {
        if self.enter(token, |room| room.greet(id, name))? {
            self.notify();
        }
        Some(())
    }

    pub(super) async fn search(&self, query: &str) -> AppResult<Vec<Track>> {
        let _turn = self
            .searches
            .acquire()
            .await
            .map_err(|_| AppError::NotFound)?;
        let mut found = self.client.search_songs(query).await?;
        found.truncate(20);
        Ok(found)
    }

    fn change<T>(
        &self,
        action: impl FnOnce(&mut Controller) -> (Result<T, Refusal>, Vec<Effect>),
    ) -> Result<T, Refusal> {
        let mut result = Err(Refusal::Missing);
        self.player.apply(|c| {
            let (answer, effects) = action(c);
            result = answer;
            effects
        });
        result
    }

    pub(super) fn add(&self, token: &str, track: Track, name: &str) -> Result<(), Refusal> {
        let theirs = self
            .enter(token, |room| room.by.clone())
            .ok_or(Refusal::Missing)?;
        let id = self.change(|c| c.guest_add(track, |id| theirs.contains_key(id)))?;
        let name: String = name.chars().filter(|c| !c.is_control()).take(24).collect();
        self.enter(token, |room| room.by.insert(id, name.trim().to_owned()));
        self.notify();
        Ok(())
    }

    pub(super) fn move_before(&self, id: &str, before: Option<&str>) -> Result<(), Refusal> {
        self.change(|c| c.guest_move(id, before))
    }

    pub(super) fn remove(&self, id: &str) -> Result<(), Refusal> {
        self.change(|c| c.guest_remove(id))
    }
}
