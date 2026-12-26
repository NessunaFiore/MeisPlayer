//! Teléfonos vinculados y sus claves, cifrados con la cuenta de Windows.

use std::path::PathBuf;

use serde::{Deserialize, Serialize};

use super::crypto::{encode, random, Key};
use crate::error::AppResult;
use crate::session::vault;

#[derive(Clone, Serialize, Deserialize)]
pub struct Device {
    pub id: String,
    pub name: String,
    pub key: Key,
}

#[derive(Serialize, Deserialize)]
struct Saved {
    id: String,
    devices: Vec<Device>,
}

pub struct Store {
    file: PathBuf,
    saved: Saved,
}

impl Store {
    pub fn open(file: PathBuf) -> AppResult<Self> {
        let read = file.exists().then(|| {
            vault::read(&file)
                .and_then(|bytes| Ok(serde_json::from_slice::<Saved>(&bytes)?))
                .inspect_err(|error| tracing::warn!(code = error.code(), "vínculos ilegibles"))
                .ok()
        });
        let saved = match read.flatten() {
            Some(saved) => saved,
            None => Saved {
                id: encode(&random::<9>()?),
                devices: Vec::new(),
            },
        };
        Ok(Self { file, saved })
    }

    pub fn id(&self) -> &str {
        &self.saved.id
    }

    pub fn devices(&self) -> &[Device] {
        &self.saved.devices
    }

    pub fn key_of(&self, id: &str) -> Option<Key> {
        self.devices().iter().find(|d| d.id == id).map(|d| d.key)
    }

    /// Volver a vincular un teléfono reemplaza su clave.
    pub fn add(&mut self, device: Device) -> AppResult<()> {
        self.saved.devices.retain(|d| d.id != device.id);
        self.saved.devices.push(device);
        self.save()
    }

    pub fn remove(&mut self, id: &str) -> AppResult<()> {
        self.saved.devices.retain(|d| d.id != id);
        self.save()
    }

    fn save(&self) -> AppResult<()> {
        vault::write(&self.file, &serde_json::to_vec(&self.saved)?)
    }
}
