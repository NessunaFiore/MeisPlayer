//! Estado de la vinculación: quién está conectado, qué suena allí y qué se le pide.

use std::path::PathBuf;
use std::sync::{Arc, Mutex, PoisonError};

use tokio::sync::mpsc;
use tokio::task::JoinHandle;

use super::connection::Connection;
use super::crypto;
use super::discovery;
use super::pairing::Pairing;
use super::protocol::{Challenge, Message, PairRequest, Paired, Up};
use super::qr;
use super::relay;
use super::server;
use super::status::{LinkDevice, LinkStatus};
use super::store::{Device, Store};
use super::sync::ListSync;
use super::tracks::Finder;
use crate::error::{AppError, AppResult};
use crate::events::EventSink;
use crate::player::PlayerService;

pub(super) struct Inner {
    store: Store,
    pairing: Option<Pairing>,
    pair_task: Option<JoinHandle<()>>,
    pub(super) links: Vec<Connection>,
    tasks: Vec<JoinHandle<()>>,
    address: Option<String>,
    /// Dirección de la party abierta aquí.
    pub(super) party: Option<String>,
}

pub struct Hub {
    inner: Mutex<Inner>,
    /// Evita que dos cambios de ajuste seguidos abran dos veces.
    switching: tokio::sync::Mutex<()>,
    pub(super) finder: Finder,
    pub(super) sync: ListSync,
    pub(super) player: Arc<PlayerService>,
    pub(super) sink: Arc<dyn EventSink>,
    name: String,
}

impl Hub {
    pub fn open(
        file: PathBuf,
        finder: Finder,
        sync: ListSync,
        player: Arc<PlayerService>,
        sink: Arc<dyn EventSink>,
    ) -> AppResult<Arc<Self>> {
        Ok(Arc::new(Self {
            inner: Mutex::new(Inner {
                store: Store::open(file)?,
                pairing: None,
                pair_task: None,
                links: Vec::new(),
                tasks: Vec::new(),
                address: None,
                party: None,
            }),
            switching: tokio::sync::Mutex::new(()),
            finder,
            sync,
            player,
            sink,
            name: std::env::var("COMPUTERNAME").unwrap_or_else(|_| "PC".to_owned()),
        }))
    }

    pub(super) fn lock(&self) -> std::sync::MutexGuard<'_, Inner> {
        self.inner.lock().unwrap_or_else(PoisonError::into_inner)
    }

    /// Abre o cierra la puerta en la red. Apagada no se escucha nada.
    pub async fn set_enabled(self: &Arc<Self>, on: bool) -> AppResult<()> {
        let _turn = self.switching.lock().await;
        if on != self.lock().tasks.is_empty() {
            return Ok(());
        }
        if on {
            let listener = server::bind().await?;
            let port = listener.local_addr()?.port();
            let address = discovery::local_address().await;
            let mut info = self.info();
            info["port"] = port.into();
            let hub = self.clone();
            let mut inner = self.lock();
            inner.address = address.map(|ip| format!("{ip}:{port}"));
            let relay_hub = self.clone();
            inner.tasks = vec![
                tokio::spawn(server::serve(listener, self.clone())),
                tokio::spawn(async move { hub.watch().await }),
                tokio::spawn(relay::run(relay_hub)),
                tokio::spawn(self.clone().keep_lists_equal()),
                tokio::spawn(async move {
                    if let Err(error) = discovery::answer(info).await {
                        tracing::warn!(%error, "sin búsqueda automática en la red");
                    }
                }),
            ];
        } else {
            let mut inner = self.lock();
            inner.tasks.drain(..).for_each(|task| task.abort());
            if let Some(task) = inner.pair_task.take() {
                task.abort();
            }
            inner.links.clear();
            inner.pairing = None;
            inner.address = None;
        }
        self.notify();
        Ok(())
    }

    pub fn name(&self) -> &str {
        &self.name
    }

    /// Se cuenta a los teléfonos vinculados.
    pub fn set_party(&self, url: Option<String>) {
        self.lock().party = url;
    }

    pub(super) fn pc_id(&self) -> String {
        self.lock().store.id().to_owned()
    }

    pub(super) fn has_devices(&self) -> bool {
        !self.lock().store.devices().is_empty()
    }

    pub fn info(&self) -> serde_json::Value {
        serde_json::json!({ "app": "meisplayer", "id": self.lock().store.id(), "name": self.name })
    }

    pub fn status(&self) -> LinkStatus {
        let inner = self.lock();
        let device = |saved: &Device| {
            let link = inner
                .links
                .iter()
                .find(|l| l.device == saved.id && l.active() && l.open());
            LinkDevice {
                id: saved.id.clone(),
                name: saved.name.clone(),
                online: link.is_some(),
                playback: link.and_then(|l| l.playback.clone()),
                upcoming: link.map(|l| l.upcoming.clone()).unwrap_or_default(),
            }
        };
        let code = inner
            .pairing
            .as_ref()
            .filter(|p| p.alive())
            .map(|p| p.code.clone());
        LinkStatus {
            listening: !inner.tasks.is_empty(),
            name: self.name.clone(),
            address: inner.address.clone(),
            qr: inner
                .address
                .as_deref()
                .zip(code.as_deref())
                .and_then(|(address, code)| qr::rows(address, code)),
            code,
            devices: inner.store.devices().iter().map(device).collect(),
        }
    }

    pub(super) fn notify(&self) {
        match serde_json::to_value(self.status()) {
            Ok(value) => self.sink.emit("link://changed", value),
            Err(error) => tracing::error!(%error, "vinculación no serializable"),
        }
    }

    pub fn start_pairing(self: &Arc<Self>) -> AppResult<()> {
        let pairing = Pairing::new()?;
        let code = pairing.code.clone();
        {
            let mut inner = self.lock();
            if let Some(task) = inner.pair_task.take() {
                task.abort();
            }
            inner.pairing = Some(pairing);
            inner.pair_task = Some(tokio::spawn(relay::pair_channel(self.clone(), code)));
        }
        self.notify();
        Ok(())
    }

    pub fn stop_pairing(&self) {
        let mut inner = self.lock();
        if let Some(task) = inner.pair_task.take() {
            task.abort();
        }
        inner.pairing = None;
        drop(inner);
        self.notify();
    }

    pub fn forget(&self, device: &str) -> AppResult<()> {
        {
            let mut inner = self.lock();
            inner.links.retain(|l| l.device != device);
            inner.store.remove(device)?;
        }
        self.notify();
        Ok(())
    }

    /// Entrega al teléfono su clave definitiva, cifrada con la del código.
    pub fn pair(&self, request: &PairRequest) -> AppResult<String> {
        self.pair_with_extra(request, &[])
    }

    /// Emparejamiento online con secreto efímero ECDH (el servidor nunca deriva la clave).
    pub(super) fn pair_with_extra(&self, req: &PairRequest, extra: &[u8]) -> AppResult<String> {
        let answer = {
            let mut inner = self.lock();
            let (temporary, name) = inner
                .pairing
                .as_mut()
                .ok_or(AppError::AuthRequired)?
                .check_with_extra(req, extra)?;
            let key: crypto::Key = crypto::random()?;
            let paired = Paired {
                id: inner.store.id().to_owned(),
                name: self.name.clone(),
                key: crypto::encode(&key),
            };
            let answer = crypto::seal(&temporary, "pc", &paired)?;
            inner.store.add(Device {
                id: req.device.clone(),
                name,
                key,
            })?;
            inner.pairing = None;
            answer
        };
        self.notify();
        Ok(answer)
    }

    /// Abre el canal hacia el teléfono. Hasta que él conteste no cuenta como conectado.
    pub fn connect(&self, device: &str, hello: &str) -> AppResult<mpsc::Receiver<String>> {
        let mut inner = self.lock();
        let key = inner.store.key_of(device).ok_or(AppError::AuthRequired)?;
        let hello: Challenge = crypto::open(&key, "phone", hello)?;
        let (sender, receiver) = mpsc::channel(64);
        let mut link = Connection::new(device, key, hello.challenge, sender)?;
        link.send(Message::Hello {
            name: self.name.clone(),
        });
        inner
            .links
            .retain(|l| l.open() && (l.device != device || l.active()));
        inner.links.push(link);
        Ok(receiver)
    }

    pub fn receive(self: &Arc<Self>, device: &str, sealed: &str) -> AppResult<()> {
        let (first, message) = {
            let mut inner = self.lock();
            let key = inner.store.key_of(device).ok_or(AppError::AuthRequired)?;
            let up: Up = crypto::open(&key, "phone", sealed)?;
            let sid = up.sid.clone();
            let link = inner
                .links
                .iter_mut()
                .find(|l| l.device == device && l.sid == sid)
                .ok_or(AppError::AuthRequired)?;
            let first = !link.active();
            let message = link.accept(up)?;
            match &message {
                Message::State { playback } => link.playback = Some(playback.clone()),
                Message::Upcoming { tracks } => link.upcoming.clone_from(tracks),
                _ => {}
            }
            if first {
                inner.links.retain(|l| l.device != device || l.sid == sid);
            }
            (first, message)
        };
        if first {
            self.sync_wrapped(device.to_owned());
        }
        self.obey(device, message);
        self.notify();
        Ok(())
    }
}
