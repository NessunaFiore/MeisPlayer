//! Lo que la interfaz sabe de la vinculación.

use serde::Serialize;
use ts_rs::TS;

use super::connection::Connection;
use super::hub::Hub;
use super::protocol::{LinkTrack, Playback};
use super::qr;
use super::store::Device;

#[derive(Debug, Clone, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct LinkDevice {
    pub id: String,
    pub name: String,
    pub online: bool,
    pub playback: Option<Playback>,
    pub upcoming: Vec<LinkTrack>,
}

#[derive(Debug, Clone, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct LinkStatus {
    /// Escuchando en la red local.
    pub listening: bool,
    pub name: String,
    /// Para escribirla a mano si el teléfono no encuentra el equipo.
    pub address: Option<String>,
    pub code: Option<String>,
    /// Lo mismo en forma de QR: filas de unos y ceros.
    pub qr: Option<Vec<String>>,
    /// El teléfono que lleva la música, si no la lleva este equipo.
    pub active: Option<String>,
    /// Lo que tiene en pausa viene de camino a este equipo.
    pub bringing: bool,
    pub devices: Vec<LinkDevice>,
}

impl Hub {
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
                playback: link.and_then(Connection::heard),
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
            active: self.outlet.device(),
            bringing: self.outlet.resume().bringing(),
            devices: inner.store.devices().iter().map(device).collect(),
        }
    }

    pub(super) fn notify(&self) {
        match serde_json::to_value(self.status()) {
            Ok(value) => self.sink.emit("link://changed", value),
            Err(error) => tracing::error!(%error, "vinculación no serializable"),
        }
    }
}
