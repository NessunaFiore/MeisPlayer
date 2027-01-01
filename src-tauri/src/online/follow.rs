//! Copia la sala en el reproductor y nota lo que se toca aquí.

use std::collections::{HashMap, HashSet};
use std::time::{Duration, Instant};

use super::mirror::{Change, Mirror};
use super::protocol::{add_all, add_all_at, Mode, Request, RoomState};
use super::session::Session;
use crate::link::outgoing;
use crate::model::{Track, TrackRef};
use crate::player::Wanted;

/// Lo más que se espera la respuesta a un cambio de aquí.
const ANSWER: Duration = Duration::from_secs(3);
/// Canciones de la cola de aquí con las que empieza una sala nueva.
const STARTING: usize = 15;

impl Session {
    /// La sala nueva empieza con lo que suena aquí, sin cortarlo.
    pub(super) fn bring_queue(&mut self) {
        let (state, queue) = self.online.player.read(|c| (c.state(), c.snapshot()));
        let Some(current) = state.item else {
            return;
        };
        let next = queue
            .upcoming_ids
            .iter()
            .filter_map(|id| queue.items.iter().find(|i| &i.item_id == id));
        let mut seen = std::collections::HashSet::new();
        for (n, item) in std::iter::once(&current)
            .chain(next)
            .filter(|i| seen.insert(i.track.id.clone()))
            .take(STARTING)
            .enumerate()
        {
            // La sala numera las canciones en orden de llegada.
            let id = format!("s{}", n + 1);
            self.found.insert(id.clone(), Some(item.track.clone()));
            self.mirror.items.push((id, item.item_id.clone()));
            let mut track = outgoing(&item.track);
            if n == 0 {
                // La que suena ya sabe cuánto dura, aunque sus datos no lo digan.
                track.duration_ms = track.duration_ms.or(state.duration_ms);
            }
            self.outbox.push(Request::Add { track, end: true });
        }
        self.starting = self.mirror.items.len();
        // Cero es el minuto de una sala que aún no recibió el de aquí.
        let position_ms = state.position_ms.max(1);
        self.outbox
            .push(match self.online.player.read(|c| c.seen()).playing {
                Some(true) => Request::Seek { position_ms },
                _ => Request::Pause {
                    position_ms: Some(position_ms),
                },
            });
    }

    pub(super) fn sounds_here(&self, state: &RoomState) -> bool {
        state.mode == Mode::All || state.player.as_ref() == Some(&self.me)
    }

    /// Deja la cola de aquí como la de la sala.
    pub(super) async fn apply(&mut self) {
        let Some(state) = self.state.clone() else {
            return;
        };
        if self.starting > 0 {
            // Falta que lleguen todas y el minuto.
            if state.queue.len() < self.starting || state.position_ms == 0 && state.playing {
                return;
            }
            self.starting = 0;
        }
        self.find(&state).await;
        let known: HashMap<&String, &String> =
            self.mirror.items.iter().map(|(r, l)| (r, l)).collect();
        let rows: Vec<(String, Option<String>, Track)> = state
            .queue
            .iter()
            .filter_map(|item| {
                let track = self.found.get(&item.id)?.clone()?;
                Some((
                    item.id.clone(),
                    known.get(&item.id).map(|l| (*l).clone()),
                    track,
                ))
            })
            .collect();
        let rooms: Vec<String> = rows.iter().map(|(room, ..)| room.clone()).collect();
        let current = rooms
            .iter()
            .position(|id| Some(id) == state.current.as_ref());
        let here = self.sounds_here(&state);
        // Donde no suena no hace falta mover el audio cada vez.
        let position_ms = if here {
            u32::try_from(self.position(&state)).unwrap_or_default()
        } else {
            self.online.player.read(|c| c.seen()).position_ms
        };
        let wanted = Wanted {
            current,
            items: rows.into_iter().map(|(_, l, track)| (l, track)).collect(),
            position_ms,
            playing: state.playing && here,
        };
        let mut mirror = Mirror::default();
        self.online.player.apply(|c| {
            let (ids, effects) = c.follow_room(wanted);
            mirror.items = rooms.into_iter().zip(ids).collect();
            mirror.seen = c.seen();
            effects
        });
        self.mirror = mirror;
        self.maybe_extend(&state).await;
    }

    /// Cuando la sala llega a la última canción, el anfitrión mezcla recomendaciones de todos.
    async fn maybe_extend(&mut self, state: &RoomState) {
        if !self.online.status().host || !state.playing {
            return;
        }
        let Some(last) = state.queue.last() else {
            return;
        };
        if state.current.as_deref() != Some(last.id.as_str())
            || self.extended_for.as_deref() == Some(last.id.as_str())
        {
            return;
        }
        self.extended_for = Some(last.id.clone());

        // Intercala semillas de todos los participantes + la última canción de la sala.
        let mut seeds: Vec<String> = Vec::new();
        for round in 0..3 {
            for member in &state.members {
                if let Some(id) = member.seeds.get(round) {
                    if !seeds.contains(id) {
                        seeds.push(id.clone());
                    }
                }
            }
        }
        if let Some(id) = last.track.video_id.as_ref() {
            if !seeds.contains(id) {
                seeds.push(id.clone());
            }
        }
        seeds.truncate(3);
        if seeds.is_empty() {
            return;
        }

        let mut pools: Vec<Vec<Track>> = Vec::new();
        for vid in seeds {
            let probe = Track {
                id: format!("ytmusic:{vid}"),
                source: TrackRef::Stream { video_id: vid },
                title: String::new(),
                artists: vec![],
                album: None,
                duration_ms: None,
                cover_url: None,
                cover_key: None,
            };
            let res = tokio::time::timeout(
                Duration::from_secs(6),
                self.online.player.similar_to(&probe),
            )
            .await;
            if let Ok(Ok(list)) = res {
                if !list.is_empty() {
                    pools.push(list);
                }
            }
        }
        if pools.is_empty() {
            return;
        }

        let mut seen_ids: HashSet<String> = state
            .queue
            .iter()
            .filter_map(|i| i.track.video_id.clone())
            .collect();
        let mut seen_titles: HashSet<String> = state
            .queue
            .iter()
            .map(|i| i.track.title.trim().to_lowercase())
            .collect();
        let mut chosen = Vec::new();
        let max_len = pools.iter().map(Vec::len).max().unwrap_or(0);
        'outer: for idx in 0..max_len {
            for pool in &pools {
                let Some(track) = pool.get(idx) else {
                    continue;
                };
                let vid = match &track.source {
                    TrackRef::Stream { video_id } => video_id.clone(),
                    TrackRef::Local { .. } => continue,
                };
                let key = track.title.trim().to_lowercase();
                if !seen_ids.insert(vid) || !seen_titles.insert(key) {
                    continue;
                }
                chosen.push(outgoing(track));
                if chosen.len() >= 8 {
                    break 'outer;
                }
            }
        }
        if !chosen.is_empty() {
            self.outbox.extend(add_all_at(chosen, true));
        }
    }

    /// Busca las canciones nuevas. Las que traen el id de YouTube no necesitan red.
    pub(super) async fn find(&mut self, state: &RoomState) {
        self.found
            .retain(|id, _| state.queue.iter().any(|item| &item.id == id));
        for item in &state.queue {
            if self.found.contains_key(&item.id) {
                continue;
            }
            let search = self.online.finder.resolve(vec![item.track.clone()]);
            let found = tokio::time::timeout(Duration::from_secs(8), search).await;
            let track = found.ok().and_then(Result::ok).and_then(|mut t| t.pop());
            self.found.insert(item.id.clone(), track);
        }
    }

    /// ¿Alguien tocó algo aquí?
    /// Verdadero si la cola de aquí cambió y hay que volver a copiar la de la sala.
    pub(super) fn look(&mut self) -> bool {
        if let Some(since) = self.waiting {
            if since.elapsed() < ANSWER {
                return false;
            }
            self.waiting = None;
        }
        let Some(state) = self.state.as_ref().filter(|_| self.starting == 0) else {
            return false;
        };
        let (now, queue) = self.online.player.read(|c| (c.seen(), c.snapshot()));
        let changes = self.mirror.changes(&now);
        if changes.is_empty() {
            return now.ids != self.mirror.seen.ids;
        }
        if matches!(&changes[..], [Change::Add(id)] if now.current.as_ref() == Some(id)) {
            self.online.emit("online://added", ());
        }
        let from = state.current.clone().unwrap_or_default();
        let here = self.sounds_here(state);
        let mut added = vec![];
        for change in changes {
            let request = match change {
                Change::Add(local) => {
                    let item = queue.items.iter().find(|i| i.item_id == local);
                    added.extend(item.map(|item| outgoing(&item.track)));
                    None
                }
                Change::Remove(id) => Some(Request::Remove { id }),
                Change::Move { id, before } => Some(Request::Move { id, before }),
                Change::Next => Some(Request::Next { from: from.clone() }),
                Change::Previous => Some(Request::Previous { from: from.clone() }),
                Change::Jump(id) => Some(Request::Jump { id }),
                // Aquí está en silencio: el botón vale para el que suena.
                Change::Play if !here && state.playing => {
                    Some(Request::Pause { position_ms: None })
                }
                Change::Play => Some(Request::Play),
                Change::Pause => Some(Request::Pause {
                    position_ms: Some(now.position_ms),
                }),
                Change::Seek(position_ms) => Some(Request::Seek { position_ms }),
            };
            self.outbox.extend(request);
        }
        self.outbox.extend(add_all(added));
        self.waiting = Some(Instant::now());
        false
    }
}
