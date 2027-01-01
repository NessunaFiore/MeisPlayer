//! Qué cambió en cada lado desde la última vez que una lista quedó igual.

use std::collections::HashSet;

/// La misma canción en los dos dispositivos. Falta un lado si allí no se encontró.
#[derive(Debug, Clone, PartialEq)]
pub struct Pair {
    pub pc: Option<String>,
    pub phone: Option<String>,
}

#[derive(Debug, Default, PartialEq)]
pub struct Changes {
    /// Siguen vigentes, más las que el teléfono aún debe quitar.
    pub pairs: Vec<Pair>,
    pub drop_pc: Vec<String>,
    pub drop_phone: Vec<String>,
    pub new_pc: Vec<String>,
    pub new_phone: Vec<String>,
}

/// Lo que estaba en los dos y falta en uno, se borró ahí. Lo que nunca estuvo en los dos, es nuevo.
pub fn compare(pc: &[String], phone: &[String], before: Vec<Pair>) -> Changes {
    let here: HashSet<&str> = pc.iter().map(String::as_str).collect();
    let there: HashSet<&str> = phone.iter().map(String::as_str).collect();
    let on = |set: &HashSet<&str>, id: &Option<String>| id.as_deref().map(|id| set.contains(id));
    let mut changes = Changes::default();
    let (mut known_pc, mut known_phone) = (HashSet::new(), HashSet::new());
    let (mut kept_pc, mut kept_phone) = (HashSet::new(), HashSet::new());
    let mut gone = Vec::new();
    for pair in before {
        known_pc.extend(pair.pc.clone());
        known_phone.extend(pair.phone.clone());
        match (on(&here, &pair.pc), on(&there, &pair.phone)) {
            (Some(true), Some(true) | None) | (None, Some(true)) => {
                kept_pc.extend(pair.pc.clone());
                kept_phone.extend(pair.phone.clone());
                changes.pairs.push(pair);
            }
            (Some(true), Some(false)) | (Some(false), Some(true)) => gone.push(pair),
            _ => {}
        }
    }
    for pair in gone {
        let (Some(pc), Some(phone)) = (pair.pc.clone(), pair.phone.clone()) else {
            continue;
        };
        // Otra canción de la lista puede seguir usando la misma pareja.
        if here.contains(pc.as_str()) {
            if !kept_pc.contains(&pc) {
                changes.drop_pc.push(pc);
            }
        } else if !kept_phone.contains(&phone) {
            changes.drop_phone.push(phone);
            changes.pairs.push(pair);
        }
    }
    let fresh = |all: &[String], known: &HashSet<String>| {
        all.iter()
            .filter(|id| !known.contains(*id))
            .cloned()
            .collect()
    };
    changes.new_pc = fresh(pc, &known_pc);
    changes.new_phone = fresh(phone, &known_phone);
    changes
}

/// En el orden del PC; las que solo tiene el teléfono, al final.
pub fn arrange(pairs: &mut [Pair], pc: &[String]) {
    let place: std::collections::HashMap<&str, usize> = pc
        .iter()
        .enumerate()
        .map(|(i, id)| (id.as_str(), i))
        .collect();
    pairs.sort_by_key(|p| {
        let found = p.pc.as_deref().and_then(|id| place.get(id));
        found.copied().unwrap_or(usize::MAX)
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ids(text: &str) -> Vec<String> {
        text.split_whitespace().map(str::to_owned).collect()
    }

    fn pair(pc: &str, phone: &str) -> Pair {
        let side = |id: &str| (id != "-").then(|| id.to_owned());
        Pair {
            pc: side(pc),
            phone: side(phone),
        }
    }

    #[test]
    fn a_removed_song_leaves_both_sides() {
        let before = vec![pair("a", "A"), pair("b", "B"), pair("c", "C")];
        let changes = compare(&ids("a b"), &ids("A C"), before);
        assert_eq!(changes.drop_pc, ids("b"));
        assert_eq!(changes.drop_phone, ids("C"));
        // Si el teléfono se desconecta antes de quitarla, no vuelve como nueva.
        assert_eq!(changes.pairs, vec![pair("a", "A"), pair("c", "C")]);
        assert!(changes.new_pc.is_empty() && changes.new_phone.is_empty());
    }

    #[test]
    fn a_song_the_other_could_not_find_is_not_a_deletion() {
        let before = vec![pair("a", "-"), pair("-", "B")];
        let changes = compare(&ids("a"), &ids("B"), before.clone());
        assert_eq!(changes.pairs, before);
        assert!(changes.drop_pc.is_empty() && changes.drop_phone.is_empty());
    }

    #[test]
    fn the_first_time_nothing_is_deleted() {
        let changes = compare(&ids("a b"), &ids("C"), vec![]);
        assert_eq!((changes.new_pc, changes.new_phone), (ids("a b"), ids("C")));
        assert!(changes.drop_pc.is_empty() && changes.drop_phone.is_empty());
    }

    #[test]
    fn two_versions_of_one_song_share_it() {
        let before = vec![pair("a", "A"), pair("b", "A")];
        let changes = compare(&ids("a"), &ids("A"), before);
        assert!(changes.drop_phone.is_empty());
        assert_eq!(changes.pairs, vec![pair("a", "A")]);
    }

    #[test]
    fn follows_the_order_of_the_computer() {
        let mut pairs = vec![pair("-", "X"), pair("a", "A"), pair("b", "B")];
        arrange(&mut pairs, &ids("b a"));
        assert_eq!(pairs, vec![pair("b", "B"), pair("a", "A"), pair("-", "X")]);
    }
}
