//! Quién está en la party, qué ha buscado y qué canción pidió cada uno.

use std::collections::HashMap;
use std::time::{Duration, Instant};

use crate::model::Track;

const GUESTS: usize = 60;
const FOUND: usize = 600;
/// La página pregunta cada segundo y medio; pasado este tiempo se da por ida.
const AWAY: Duration = Duration::from_secs(20);

struct Guest {
    name: String,
    seen: Instant,
}

#[derive(Default)]
pub struct Room {
    guests: HashMap<String, Guest>,
    /// Resultados de búsqueda: solo se puede añadir lo que se encontró aquí.
    found: HashMap<String, Track>,
    /// Elemento de la cola y quién lo pidió.
    pub by: HashMap<String, String>,
}

/// Nombre corto y sin caracteres de control.
fn tidy(name: &str) -> String {
    let clean: String = name.chars().filter(|c| !c.is_control()).take(24).collect();
    clean.trim().to_owned()
}

impl Room {
    /// Anota que sigue aquí. Devuelve si cambió la lista de invitados.
    pub fn greet(&mut self, id: &str, name: &str) -> bool {
        let known = self.guests.contains_key(id);
        if id.is_empty() || id.len() > 32 || (!known && self.guests.len() >= GUESTS) {
            return false;
        }
        let guest = Guest {
            name: tidy(name),
            seen: Instant::now(),
        };
        let name = guest.name.clone();
        let before = self.guests.insert(id.to_owned(), guest);
        before.is_none_or(|old| old.name != name)
    }

    /// Olvida a quien cerró la página.
    pub fn sweep(&mut self) -> bool {
        let before = self.guests.len();
        self.guests.retain(|_, guest| guest.seen.elapsed() < AWAY);
        before != self.guests.len()
    }

    pub fn names(&self) -> Vec<String> {
        let mut names: Vec<String> = self.guests.values().map(|g| g.name.clone()).collect();
        names.sort_by_key(|name| name.to_lowercase());
        names
    }

    pub fn remember(&mut self, tracks: &[Track]) {
        if self.found.len() + tracks.len() > FOUND {
            self.found.clear();
        }
        let known = tracks.iter().map(|t| (t.id.clone(), t.clone()));
        self.found.extend(known);
    }

    pub fn found(&self, id: &str) -> Option<Track> {
        self.found.get(id).cloned()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn counts_each_guest_once() {
        let mut room = Room::default();
        assert!(room.greet("a", " Ana\n "));
        assert!(!room.greet("a", "Ana"));
        assert!(room.greet("a", "Anita"));
        assert!(room.greet("b", &"x".repeat(80)));
        assert!(!room.greet("", "nadie"));
        assert_eq!(room.names(), ["Anita".to_owned(), "x".repeat(24)]);
        assert!(!room.sweep());
    }
}
