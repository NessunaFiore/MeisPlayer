//! Lo que se sabe de las listas de un teléfono mientras está conectado.

use std::collections::{HashMap, HashSet};
use std::time::{Duration, Instant};

use crate::link::protocol::{LinkTrack, ListInfo, Message};

const RETRY: Duration = Duration::from_secs(60);
/// Un teléfono que no contesta no bloquea las demás listas.
const SILENCE: Duration = Duration::from_secs(600);

#[derive(Default, Clone)]
pub struct Fresh {
    pub digest: String,
    pub tracks: Vec<LinkTrack>,
    pub keys: Vec<String>,
}

/// Cambios enviados al teléfono que aún no confirma.
pub struct Flight {
    pub list: u32,
    pub name: String,
    pub dropped: Vec<String>,
    pub added: Vec<String>,
    /// Orden final en el PC.
    pub order: Vec<String>,
    pub pc_digest: String,
    /// La huella de la lista del teléfono con la que se comparó.
    pub based: String,
    /// Quedó alguna canción suya sin poder buscarse.
    pub incomplete: bool,
    pub since: Instant,
}

#[derive(Default)]
pub struct Session {
    pub index: Vec<ListInfo>,
    pub dirty: bool,
    pub asked: HashMap<i64, String>,
    parts: HashMap<i64, Fresh>,
    pub fresh: HashMap<i64, Fresh>,
    pub flight: Option<Flight>,
    /// Mensajes por enviar.
    pub out: Vec<Message>,
    pub dropping: HashSet<i64>,
    holds: HashMap<u32, Instant>,
    /// Listas que ya esperaron a que el usuario eligiera el nombre.
    waited: HashSet<u32>,
}

impl Session {
    pub fn set_index(&mut self, first: bool, lists: Vec<ListInfo>) {
        // Sin Favoritos no es un índice completo: fiarse de él borraría listas.
        if !lists.iter().any(|l| l.favorites) {
            return;
        }
        if first {
            *self = Self::default();
        }
        self.index = lists;
        self.dirty = true;
    }

    /// La primera vez que los dos cambian el nombre, la lista espera un momento.
    pub fn wait_for_name(&mut self, list: u32, clash: bool) -> bool {
        if !clash {
            self.waited.remove(&list);
            return false;
        }
        let first = self.waited.insert(list);
        if first {
            self.hold(list);
        }
        first
    }

    pub fn add_part(
        &mut self,
        id: i64,
        digest: String,
        last: bool,
        tracks: Vec<LinkTrack>,
        keys: Vec<String>,
    ) {
        let part = self.parts.entry(id).or_default();
        if tracks.len() == keys.len() {
            part.tracks.extend(tracks);
            part.keys.extend(keys);
        }
        if last {
            let mut whole = self.parts.remove(&id).unwrap_or_default();
            whole.digest = digest;
            self.asked.remove(&id);
            self.fresh.insert(id, whole);
            self.dirty = true;
        }
    }

    /// El teléfono confirmó cómo quedó la lista. Lo que se sabía de ella ya no vale: compararlo
    /// con lo nuevo daría por borradas las canciones recién añadidas.
    pub fn settled(&mut self, id: i64, name: &str, digest: &str) {
        self.fresh.remove(&id);
        self.parts.remove(&id);
        self.asked.remove(&id);
        if let Some(info) = self.index.iter_mut().find(|l| l.id == id) {
            digest.clone_into(&mut info.digest);
            if !info.favorites {
                name.clone_into(&mut info.name);
            }
        } else {
            self.index.push(ListInfo {
                id,
                name: name.to_owned(),
                favorites: false,
                source: None,
                digest: digest.to_owned(),
            });
        }
    }

    pub fn hold(&mut self, list: u32) {
        self.holds.insert(list, Instant::now() + RETRY);
    }

    #[cfg(test)]
    pub fn waited_enough(&mut self) {
        self.holds.clear();
    }

    pub fn held(&self, list: u32) -> bool {
        self.holds.contains_key(&list)
    }

    /// Lo que esperaba para reintentarse vuelve a contar.
    pub fn tick(&mut self) {
        let (now, before) = (Instant::now(), self.holds.len());
        self.holds.retain(|_, until| *until > now);
        let silent = self
            .flight
            .as_ref()
            .is_some_and(|f| f.since.elapsed() > SILENCE);
        if silent {
            self.flight = None;
        }
        self.dirty |= silent || before != self.holds.len();
    }
}
