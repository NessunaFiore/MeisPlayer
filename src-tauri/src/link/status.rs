//! Lo que la interfaz sabe de la vinculación.

use serde::Serialize;
use ts_rs::TS;

use super::protocol::{LinkTrack, Playback};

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
    pub devices: Vec<LinkDevice>,
}
