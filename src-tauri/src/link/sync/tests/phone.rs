//! El teléfono simulado: las mismas reglas que `link/ListSync.kt` de Android.

use crate::link::protocol::{LinkTrack, ListInfo, Message};
use crate::link::sync::store;
use crate::model::{Track, TrackRef};

pub fn video(id: &str) -> String {
    format!("{id:_<11}")
}

pub fn track(id: &str) -> Track {
    Track {
        id: format!("ytmusic:{}", video(id)),
        source: TrackRef::Stream {
            video_id: video(id),
        },
        title: id.to_owned(),
        artists: vec!["Ana".to_owned()],
        album: None,
        duration_ms: Some(1000),
        cover_url: None,
        cover_key: None,
    }
}

pub fn song(id: &str) -> LinkTrack {
    crate::link::outgoing(&track(id))
}

#[derive(Default)]
pub struct Phone {
    pub lists: Vec<(i64, String, Vec<LinkTrack>)>,
    pub next: i64,
    /// Canciones que no encuentra.
    pub unknown: Vec<String>,
    /// Se corta justo después de aplicar los cambios.
    pub mute: bool,
}

impl Phone {
    pub fn new() -> Self {
        Self {
            lists: vec![(1, "favorites".to_owned(), vec![])],
            next: 2,
            ..Self::default()
        }
    }

    pub fn add(&mut self, name: &str, songs: &str) {
        let songs = songs.split_whitespace().map(song).collect();
        self.lists.push((self.next, name.to_owned(), songs));
        self.next += 1;
    }

    pub fn list(&mut self, name: &str) -> &mut Vec<LinkTrack> {
        let found = self.lists.iter_mut().find(|l| l.1 == name);
        &mut found.expect("lista").2
    }

    pub fn digest(&self, id: i64) -> String {
        let list = self.lists.iter().find(|l| l.0 == id);
        list.map(|(_, name, songs)| store::digest(name, &keys(songs)))
            .unwrap_or_default()
    }

    pub fn index(&self, first: bool) -> Message {
        let lists = self.lists.iter().map(|(id, name, _)| ListInfo {
            id: *id,
            name: name.clone(),
            favorites: *id == 1,
            source: None,
            digest: self.digest(*id),
        });
        Message::ListIndex {
            first,
            lists: lists.collect(),
        }
    }

    pub fn obey(&mut self, message: Message) -> Vec<Message> {
        match message {
            Message::ListWant { ids } => ids
                .into_iter()
                .filter_map(|id| {
                    let songs = self.lists.iter().find(|l| l.0 == id)?.2.clone();
                    Some(Message::ListTracks {
                        id,
                        digest: self.digest(id),
                        last: true,
                        keys: keys(&songs),
                        tracks: songs,
                    })
                })
                .collect(),
            Message::ListDrop { id } => {
                self.lists.retain(|l| l.0 != id);
                vec![self.index(false)]
            }
            Message::ListPatch {
                token,
                id,
                name,
                drop,
                add,
                order,
                ..
            } => {
                let before = self.digest(id);
                let id = if id == 0 {
                    self.add(&name, "");
                    self.next - 1
                } else {
                    id
                };
                let unknown = &self.unknown;
                let found: Vec<Option<String>> = add
                    .iter()
                    .map(|s| Some(s.title.clone()).filter(|t| !unknown.contains(t)))
                    .collect();
                let list = self.lists.iter_mut().find(|l| l.0 == id).expect("lista");
                if id != 1 {
                    list.1 = name;
                }
                list.2.retain(|s| !drop.contains(&s.title));
                for (song, key) in add.into_iter().zip(&found) {
                    if key.is_some() && !list.2.iter().any(|s| s.title == song.title) {
                        list.2.push(song);
                    }
                }
                let place = |title: &String| {
                    order.iter().position(|key| match key.strip_prefix('+') {
                        Some(n) => found[n.parse::<usize>().expect("n")].as_ref() == Some(title),
                        None => key == title,
                    })
                };
                list.2
                    .sort_by_key(|s| place(&s.title).unwrap_or(usize::MAX));
                if self.mute {
                    return vec![];
                }
                vec![
                    Message::ListApplied {
                        token,
                        id,
                        before,
                        digest: self.digest(id),
                        keys: found,
                    },
                    self.index(false),
                ]
            }
            _ => vec![],
        }
    }
}

pub fn keys(songs: &[LinkTrack]) -> Vec<String> {
    songs.iter().map(|s| s.title.clone()).collect()
}
