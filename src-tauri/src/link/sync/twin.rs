//! Igualar una lista con su gemela del teléfono.

use std::collections::{HashMap, HashSet};
use std::time::Instant;

use super::merge::{arrange, compare, Pair};
use super::session::{Flight, Fresh, Session};
use super::store::{self, PcList, Row};
use super::ListSync;
use crate::error::AppResult;
use crate::library::playlists;
use crate::link::protocol::{LinkTrack, ListInfo, Message};
use crate::link::tracks::outgoing;
use crate::model::{Track, TrackRef};

/// Canciones por mensaje: el puente de internet no admite mensajes muy grandes.
const PART: usize = 250;

fn same(a: &LinkTrack, b: &LinkTrack) -> bool {
    let words = |t: &LinkTrack| {
        (
            t.title.trim().to_lowercase(),
            t.artists.join(", ").to_lowercase(),
        )
    };
    (a.video_id.is_some() && a.video_id == b.video_id) || words(a) == words(b)
}

/// El nombre que queda: gana quien lo cambió y, si fueron los dos, el PC.
fn settle<'a>(before: &str, pc: &'a str, phone: &'a str) -> &'a str {
    if pc == before {
        phone
    } else {
        pc
    }
}

/// Los dos le cambiaron el nombre, cada uno a otro distinto.
fn both_renamed(list: &PcList, info: &ListInfo, row: &Row) -> bool {
    !list.favorites && info.name != list.name && ![&info.name, &list.name].contains(&&row.name)
}

impl ListSync {
    /// Con el buzón activado, elige el usuario. Si no llega a saberse, decide el PC como siempre.
    pub(super) async fn awaits_name(
        &self,
        session: &mut Session,
        list: &PcList,
        info: &ListInfo,
        row: &Row,
    ) -> AppResult<bool> {
        let clash = both_renamed(list, info, row)
            && self.finder.db.call(|c| crate::sync::in_group(c)).await?;
        Ok(session.wait_for_name(list.id, clash))
    }

    fn travelling(&self, track: &Track) -> LinkTrack {
        let mut song = outgoing(track);
        // Un archivo bajado con la app sabe de qué canción en línea salió.
        if let TrackRef::Local { path } = &track.source {
            song.video_id = self.saved.video_of(path.as_ref());
            song.cover_url = song
                .video_id
                .as_ref()
                .map(|id| format!("https://i.ytimg.com/vi/{id}/hqdefault.jpg"));
        }
        song
    }

    pub(super) async fn equalize(
        &self,
        device: &str,
        session: &mut Session,
        list: &PcList,
        twin: Option<(&ListInfo, &Row)>,
        fresh: Option<Fresh>,
    ) -> AppResult<()> {
        let (owner, id) = (device.to_owned(), list.id);
        let (tracks, before) = self
            .finder
            .db
            .call(move |c| Ok((playlists::tracks(c, id)?, store::pairs(c, &owner, id)?)))
            .await?;
        let here: Vec<String> = tracks.iter().map(|t| t.id.clone()).collect();
        let fresh = fresh.unwrap_or_else(|| Fresh {
            keys: before.iter().filter_map(|p| p.phone.clone()).collect(),
            ..Fresh::default()
        });
        let mut changes = compare(&here, &fresh.keys, before);

        // Lo nuevo de un lado puede ser lo nuevo del otro.
        let songs: HashMap<&str, LinkTrack> = tracks
            .iter()
            .filter(|t| changes.new_pc.contains(&t.id))
            .map(|t| (t.id.as_str(), self.travelling(t)))
            .collect();
        let sent: HashMap<&String, &LinkTrack> = fresh.keys.iter().zip(&fresh.tracks).collect();
        let (mut arriving, mut wanted) = (Vec::new(), Vec::new());
        for key in std::mem::take(&mut changes.new_phone) {
            let Some(song) = sent.get(&key) else { continue };
            let twin = changes
                .new_pc
                .iter()
                .position(|id| same(&songs[id.as_str()], song));
            if let Some(at) = twin {
                changes.pairs.push(Pair {
                    pc: Some(changes.new_pc.remove(at)),
                    phone: Some(key),
                });
            } else {
                arriving.push(key);
                wanted.push((*song).clone());
            }
        }
        let mut incomplete = false;
        let mut found: Vec<Track> = Vec::new();
        for (key, answer) in arriving
            .into_iter()
            .zip(self.finder.resolve_each(wanted).await?)
        {
            let Ok(track) = answer else {
                incomplete = true;
                continue;
            };
            changes.pairs.push(Pair {
                pc: track.as_ref().map(|t| t.id.clone()),
                phone: Some(key),
            });
            if let Some(track) = &track {
                // Cambió su versión por otra de la misma canción: no se borró.
                changes.drop_pc.retain(|id| *id != track.id);
                let lone = |p: &Pair| p.phone.is_none() && p.pc.as_ref() == Some(&track.id);
                changes.pairs.retain(|p| !lone(p));
            }
            // Puede ser otra versión de una que ya estaba aquí: se empareja sin repetirla.
            found.extend(track.filter(|t| !here.contains(&t.id)));
        }

        let mut order: Vec<String> = here;
        order.retain(|id| !changes.drop_pc.contains(id));
        let mut listed: HashSet<String> = order.iter().cloned().collect();
        found.retain(|t| listed.insert(t.id.clone()));
        order.extend(found.iter().map(|t| t.id.clone()));
        arrange(&mut changes.pairs, &order);

        let name = match twin {
            Some((info, row)) if !list.favorites => settle(&row.name, &list.name, &info.name),
            _ => &list.name,
        }
        .to_owned();
        let changed = !found.is_empty() || !changes.drop_pc.is_empty() || name != list.name;
        let pc_digest = store::digest(&name, &order);

        let add: Vec<LinkTrack> = changes
            .new_pc
            .iter()
            .map(|id| songs[id.as_str()].clone())
            .collect();
        let sequence = sequence(&order, &changes.pairs, &changes.new_pc);
        let renamed = twin.is_some_and(|(info, _)| !list.favorites && info.name != name);
        let moved = {
            let left = |keys: &Vec<String>| -> Vec<String> {
                let gone = &changes.drop_phone;
                keys.iter().filter(|k| !gone.contains(k)).cloned().collect()
            };
            let now = left(&fresh.keys);
            let mut then = sequence.clone();
            then.extend(now.iter().filter(|k| !sequence.contains(k)).cloned());
            then != now
        };
        let patch =
            twin.is_none() || renamed || moved || !changes.drop_phone.is_empty() || !add.is_empty();

        let row = twin.map(|(info, row)| Row {
            name: name.clone(),
            // Hasta que el teléfono confirme, lo enviado no se da por hecho.
            pc_digest: if patch {
                row.pc_digest.clone()
            } else {
                pc_digest.clone()
            },
            phone_digest: if patch {
                row.phone_digest.clone()
            } else if incomplete {
                String::new()
            } else {
                info.digest.clone()
            },
            ..row.clone()
        });
        if incomplete {
            session.hold(list.id);
        }
        let (owner, title) = (device.to_owned(), name.clone());
        let (drop_pc, pairs) = (changes.drop_pc, changes.pairs);
        self.finder
            .db
            .call(move |c| {
                store::apply(c, id, &title, &drop_pc, found)?;
                if let Some(row) = row {
                    // El nombre anterior se guarda hasta que el teléfono reciba el nuevo.
                    store::save_row(c, &owner, &row)?;
                    store::save_pairs(c, &owner, id, &pairs)?;
                }
                Ok(())
            })
            .await?;
        if changed {
            self.refresh_lists();
        }
        if !patch {
            return Ok(());
        }
        session.flight = Some(Flight {
            list: list.id,
            name: name.clone(),
            dropped: changes.drop_phone.clone(),
            added: changes.new_pc,
            order,
            pc_digest,
            based: twin
                .map(|(info, _)| info.digest.clone())
                .unwrap_or_default(),
            incomplete,
            since: Instant::now(),
        });
        let mut parts: Vec<Vec<LinkTrack>> = add.chunks(PART).map(<[_]>::to_vec).collect();
        if parts.is_empty() {
            parts.push(Vec::new());
        }
        let end = parts.len() - 1;
        for (index, add) in parts.into_iter().enumerate() {
            let last = index == end;
            let only_last = |all: &[String]| if last { all.to_vec() } else { Vec::new() };
            session.out.push(Message::ListPatch {
                token: list.id,
                id: twin.map_or(0, |(info, _)| info.id),
                name: name.clone(),
                source: list.source.clone(),
                drop: only_last(&changes.drop_phone),
                add,
                order: only_last(&sequence),
                last,
            });
        }
        Ok(())
    }
}

/// El orden del PC con las claves del teléfono; "+n" es la canción n de las añadidas.
fn sequence(order: &[String], pairs: &[Pair], added: &[String]) -> Vec<String> {
    let keys: HashMap<&str, &String> = pairs
        .iter()
        .filter_map(|p| Some((p.pc.as_deref()?, p.phone.as_ref()?)))
        .collect();
    let new: HashMap<&str, usize> = added
        .iter()
        .enumerate()
        .map(|(i, id)| (id.as_str(), i))
        .collect();
    let mut seen = HashSet::new();
    order
        .iter()
        .filter_map(|id| match keys.get(id.as_str()) {
            Some(key) => Some((*key).clone()),
            None => new.get(id.as_str()).map(|n| format!("+{n}")),
        })
        .filter(|key| seen.insert(key.clone()))
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn whoever_renames_a_list_wins() {
        assert_eq!(settle("A", "A", "B"), "B");
        assert_eq!(settle("A", "C", "A"), "C");
        assert_eq!(settle("A", "C", "B"), "C");
    }
}
