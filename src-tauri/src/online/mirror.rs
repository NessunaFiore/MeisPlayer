//! Compara la cola de aquí con la de la sala para saber qué tocó el usuario.

use crate::player::Seen;

/// Canciones de una lista que se mandan de una vez: las que caben en una sala.
const BATCH: usize = 200;
/// De una radio, que cambia toda la cola, solo las primeras.
const RADIO: usize = 15;

/// Cómo quedó el reproductor la última vez que se copió la sala.
#[derive(Debug, Clone, Default)]
pub struct Mirror {
    /// Id en la sala e id en la cola de aquí.
    pub items: Vec<(String, String)>,
    pub seen: Seen,
}

#[derive(Debug, PartialEq)]
pub enum Change {
    /// Id en la cola de aquí.
    Add(String),
    Remove(String),
    Move {
        id: String,
        before: Option<String>,
    },
    Next,
    Previous,
    Jump(String),
    Play,
    Pause,
    Seek(u32),
}

impl Mirror {
    fn room(&self, local: &str) -> Option<&String> {
        self.items.iter().find(|(_, l)| l == local).map(|(r, _)| r)
    }

    pub fn changes(&self, now: &Seen) -> Vec<Change> {
        let known = |id: &String| self.room(id).is_some();
        // Tocar una canción reemplaza la cola de aquí; en una party solo la agrega.
        if let Some(id) = now.current.as_ref().filter(|id| !known(id)) {
            return vec![Change::Add(id.clone())];
        }
        // Vaciar la cola de aquí no vacía la de todos.
        if now.ids.is_empty() {
            return vec![];
        }
        let mut changes: Vec<Change> = self
            .items
            .iter()
            .filter(|(_, local)| !now.ids.contains(local))
            .map(|(room, _)| Change::Remove(room.clone()))
            .collect();
        // Se quitan de una en una. Si faltan varias es que se puso una radio u otra lista.
        let mut most = BATCH;
        if changes.len() > 1 {
            changes.clear();
            most = RADIO;
        }
        let added = now.ids.iter().filter(|id| !known(id)).take(most);
        changes.extend(added.cloned().map(Change::Add));
        if !changes.is_empty() {
            return changes;
        }
        if now.ended && !self.seen.ended {
            return vec![Change::Next];
        }
        changes.extend(self.moved(now));
        if now.current != self.seen.current {
            changes.extend(self.jumped(now));
            return changes;
        }
        match (self.seen.playing, now.playing) {
            (Some(false) | None, Some(true)) => changes.push(Change::Play),
            (Some(true), Some(false)) => changes.push(Change::Pause),
            _ if now.seeks != self.seen.seeks => changes.push(Change::Seek(now.position_ms)),
            _ => {}
        }
        changes
    }

    /// Se mueve una cada vez: es la que, al quitarla, deja las dos listas iguales.
    fn moved(&self, now: &Seen) -> Option<Change> {
        let before: Vec<&String> = self.items.iter().map(|(_, l)| l).collect();
        if before.iter().copied().eq(&now.ids) {
            return None;
        }
        let without = |list: &[&String], id: &String| -> Vec<String> {
            list.iter()
                .filter(|l| **l != id)
                .map(|l| (*l).clone())
                .collect()
        };
        let after: Vec<&String> = now.ids.iter().collect();
        let index =
            (0..after.len()).find(|i| without(&before, after[*i]) == without(&after, after[*i]))?;
        Some(Change::Move {
            id: self.room(after[index])?.clone(),
            before: after.get(index + 1).and_then(|id| self.room(id)).cloned(),
        })
    }

    fn jumped(&self, now: &Seen) -> Option<Change> {
        let at = |id: &Option<String>| self.items.iter().position(|(_, l)| Some(l) == id.as_ref());
        let (from, to) = (at(&self.seen.current), at(&now.current)?);
        Some(match from {
            Some(from) if to == from + 1 => Change::Next,
            Some(from) if to + 1 == from => Change::Previous,
            _ => Change::Jump(self.items[to].0.clone()),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn seen(ids: &str, current: &str) -> Seen {
        Seen {
            ids: ids.split_whitespace().map(str::to_owned).collect(),
            current: Some(current.to_owned()),
            playing: Some(true),
            ended: false,
            seeks: 0,
            position_ms: 0,
        }
    }

    fn mirror() -> Mirror {
        let items = ["1", "2", "3", "4"].map(|n| (format!("s{n}"), format!("q{n}")));
        Mirror {
            items: items.to_vec(),
            seen: seen("q1 q2 q3 q4", "q2"),
        }
    }

    #[test]
    fn nothing_to_say_when_nothing_changed() {
        assert!(mirror().changes(&seen("q1 q2 q3 q4", "q2")).is_empty());
        assert!(mirror().changes(&Seen::default()).is_empty());
    }

    #[test]
    fn next_previous_and_jump() {
        let to = |id| mirror().changes(&seen("q1 q2 q3 q4", id));
        assert_eq!(to("q3"), [Change::Next]);
        assert_eq!(to("q1"), [Change::Previous]);
        assert_eq!(to("q4"), [Change::Jump("s4".into())]);
    }

    #[test]
    fn adding_removing_and_moving() {
        let to = |ids| mirror().changes(&seen(ids, "q2"));
        assert_eq!(to("q1 q2 q3 q4 q9"), [Change::Add("q9".into())]);
        assert_eq!(to("q1 q2 q4"), [Change::Remove("s3".into())]);
        let moved = |id: &str, before: Option<&str>| Change::Move {
            id: id.into(),
            before: before.map(str::to_owned),
        };
        assert_eq!(to("q1 q4 q2 q3"), [moved("s4", Some("s2"))]);
        assert_eq!(to("q2 q3 q4 q1"), [moved("s1", None)]);
        // Una radio deja la que suena y cambia el resto: se agrega, no se borra lo de los demás.
        assert_eq!(to("q2 q9"), [Change::Add("q9".into())]);
        // Tocar una canción en Explorar reemplaza la cola: solo se agrega esa.
        assert_eq!(
            mirror().changes(&seen("q8 q9", "q8")),
            [Change::Add("q8".into())]
        );
    }

    #[test]
    fn pausing_seeking_and_failing() {
        let with = |playing, seeks| {
            let mut now = seen("q1 q2 q3 q4", "q2");
            (now.playing, now.seeks, now.position_ms) = (playing, seeks, 9);
            mirror().changes(&now)
        };
        assert_eq!(with(Some(false), 0), [Change::Pause]);
        assert_eq!(with(Some(true), 1), [Change::Seek(9)]);
        assert!(with(None, 0).is_empty());
        let mut now = seen("q1 q2 q3 q4", "q2");
        (now.ended, now.playing) = (true, Some(false));
        assert_eq!(mirror().changes(&now), [Change::Next]);
    }
}
