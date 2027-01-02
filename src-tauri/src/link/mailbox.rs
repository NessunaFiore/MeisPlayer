//! Los teléfonos vinculados reciben por aquí la clave del buzón: no hay nada más que escribir.

use std::collections::BTreeMap;

use super::crypto;
use super::hub::Hub;
use super::protocol::Message;

impl Hub {
    /// La clave del buzón de este equipo, o ninguna. Se cuenta a los teléfonos conectados.
    pub fn set_mailbox(&self, key: Option<String>) {
        {
            let mut inner = self.lock();
            if inner.mailbox == key {
                return;
            }
            inner.mailbox = key;
        }
        let devices: Vec<String> = {
            let inner = self.lock();
            let links = inner.links.iter().filter(|l| l.active() && l.open());
            links.map(|l| l.device.clone()).collect()
        };
        for device in devices {
            self.tell_mailbox(&device);
        }
    }

    /// Un teléfono con una versión anterior no conoce el mensaje y lo ignora.
    pub(super) fn tell_mailbox(&self, device: &str) {
        let Some(key) = self.lock().mailbox.clone() else {
            return;
        };
        if let Err(error) = self.send(device, Message::Mailbox { key }) {
            tracing::warn!(%error, "no se pudo entregar la clave del buzón");
        }
    }

    /// La clave nueva, cerrada con la de cada teléfono que sigue vinculado: quien se quitó no la abre.
    pub fn sealed_mailbox(&self, key: &str) -> BTreeMap<String, String> {
        let inner = self.lock();
        let devices = inner.store.devices().iter();
        let sealed = devices
            .filter_map(|d| Some((d.id.clone(), crypto::seal(&d.key, "mailbox", &key).ok()?)));
        // Quién lo dice: así el teléfono que se quitó sabe de qué PC olvidarse.
        sealed
            .chain([(String::new(), inner.store.id().to_owned())])
            .collect()
    }
}
