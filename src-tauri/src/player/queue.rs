//! Elementos de la cola y su edición. No sabe nada del orden aleatorio.

use crate::model::{QueueItem, Track};

#[derive(Default)]
pub struct Queue {
    items: Vec<QueueItem>,
    current: Option<String>,
    /// Último elemento insertado con "reproducir a continuación".
    next_tail: Option<String>,
    serial: u64,
}

impl Queue {
    pub fn items(&self) -> &[QueueItem] {
        &self.items
    }

    pub fn ids(&self) -> Vec<String> {
        self.items.iter().map(|item| item.item_id.clone()).collect()
    }

    pub fn current_id(&self) -> Option<&str> {
        self.current.as_deref()
    }

    pub fn current(&self) -> Option<&QueueItem> {
        self.current.as_deref().and_then(|id| self.get(id))
    }

    pub fn get(&self, id: &str) -> Option<&QueueItem> {
        self.items.iter().find(|item| item.item_id == id)
    }

    fn position(&self, id: &str) -> Option<usize> {
        self.items.iter().position(|item| item.item_id == id)
    }

    fn wrap(&mut self, tracks: Vec<Track>) -> Vec<QueueItem> {
        tracks
            .into_iter()
            .map(|track| {
                self.serial += 1;
                QueueItem {
                    item_id: format!("q{}", self.serial),
                    track,
                }
            })
            .collect()
    }

    pub fn replace(&mut self, tracks: Vec<Track>, start: usize) {
        self.items = self.wrap(tracks);
        let start = start.min(self.items.len().saturating_sub(1));
        self.current = self.items.get(start).map(|item| item.item_id.clone());
        self.next_tail = None;
    }

    pub fn append(&mut self, tracks: Vec<Track>) -> Vec<String> {
        let added = self.wrap(tracks);
        let ids = added.iter().map(|item| item.item_id.clone()).collect();
        self.items.extend(added);
        if self.current.is_none() {
            self.current = self.items.first().map(|item| item.item_id.clone());
        }
        ids
    }

    pub fn next_tail(&self) -> Option<&str> {
        self.next_tail.as_deref()
    }

    pub fn forget_next_tail(&mut self) {
        self.next_tail = None;
    }

    /// Devuelve los ids añadidos y el elemento tras el que se insertaron.
    pub fn insert_next(&mut self, tracks: Vec<Track>) -> (Vec<String>, Option<String>) {
        let anchor = self
            .next_tail
            .clone()
            .filter(|id| self.position(id).is_some())
            .or_else(|| self.current.clone());
        let at = anchor
            .as_deref()
            .and_then(|id| self.position(id))
            .map_or(0, |index| index + 1);
        let added = self.wrap(tracks);
        let ids: Vec<String> = added.iter().map(|item| item.item_id.clone()).collect();
        self.items.splice(at..at, added);
        self.next_tail = ids.last().cloned();
        if self.current.is_none() {
            self.current = ids.first().cloned();
        }
        (ids, anchor)
    }

    /// Si se quita el actual, pasa a serlo el que ocupa su sitio.
    pub fn remove(&mut self, id: &str) -> bool {
        let Some(index) = self.position(id) else {
            return false;
        };
        self.items.remove(index);
        if self.current.as_deref() == Some(id) {
            self.current = self.items.get(index).map(|item| item.item_id.clone());
        }
        true
    }

    pub fn move_to(&mut self, id: &str, to: usize) -> bool {
        let Some(from) = self.position(id) else {
            return false;
        };
        let item = self.items.remove(from);
        self.items.insert(to.min(self.items.len()), item);
        true
    }

    pub fn set_current(&mut self, id: &str) -> bool {
        if self.position(id).is_none() {
            return false;
        }
        if self.current.as_deref() != Some(id) {
            self.current = Some(id.to_owned());
        }
        if self.next_tail.as_deref() == Some(id) {
            self.next_tail = None;
        }
        true
    }

    pub fn clear(&mut self) {
        self.items.clear();
        self.current = None;
        self.next_tail = None;
    }

    pub fn restore(&mut self, items: Vec<QueueItem>, current: Option<String>) {
        self.serial = items
            .iter()
            .filter_map(|item| item.item_id.strip_prefix('q')?.parse().ok())
            .max()
            .unwrap_or(0);
        self.items = items;
        self.current = current.filter(|id| self.position(id).is_some());
        self.next_tail = None;
    }
}
