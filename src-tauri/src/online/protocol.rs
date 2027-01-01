//! Mensajes con el servidor de `party-server`. La app de Android usa los mismos.

use serde::{Deserialize, Serialize};
use ts_rs::TS;

use crate::link::LinkTrack;

#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct Member {
    pub id: String,
    pub name: String,
    pub photo: Option<String>,
    #[serde(default)]
    pub seeds: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize, TS)]
#[ts(export)]
pub struct RoomItem {
    pub id: String,
    pub track: LinkTrack,
    pub by: Member,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub enum Mode {
    /// Suena en todos a la vez.
    All,
    /// Suena solo en uno.
    One,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct RoomState {
    pub mode: Mode,
    pub player: Option<String>,
    pub queue: Vec<RoomItem>,
    pub current: Option<String>,
    pub playing: bool,
    /// Minuto en el instante `at` del servidor. A la interfaz le llega ya calculado.
    #[ts(type = "number")]
    pub position_ms: i64,
    #[ts(type = "number")]
    pub at: i64,
    #[ts(type = "number")]
    pub now: i64,
    pub members: Vec<Member>,
}

#[derive(Debug, Deserialize)]
#[serde(tag = "t", rename_all = "camelCase")]
pub enum Incoming {
    Welcome { id: String, host: bool },
    State(Box<RoomState>),
    Refused { why: String },
}

/// Lo que alguien pide. `from` es la canción que veía al pedirlo.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize, TS)]
#[serde(tag = "t", rename_all = "camelCase")]
#[ts(export)]
pub enum Request {
    /// Suena a continuación; con `end`, después de todas.
    Add {
        track: LinkTrack,
        end: bool,
    },
    /// Varias seguidas, a continuación; con `end`, al final de la cola.
    AddMany {
        tracks: Vec<LinkTrack>,
        #[serde(default)]
        end: bool,
    },
    Remove {
        id: String,
    },
    Move {
        id: String,
        before: Option<String>,
    },
    Next {
        from: String,
    },
    Previous {
        from: String,
    },
    Jump {
        id: String,
    },
    Play,
    Pause {
        #[serde(rename = "positionMs")]
        #[ts(rename = "positionMs")]
        position_ms: Option<u32>,
    },
    Seek {
        #[serde(rename = "positionMs")]
        #[ts(rename = "positionMs")]
        position_ms: u32,
    },
    Mode {
        mode: Mode,
        player: Option<String>,
    },
    Close,
}

/// Bytes de canciones por mensaje, con margen sobre los 4096 que admite el servidor.
const GROUP: usize = 3_600;

/// Las canciones agregadas de una vez, en los mensajes que hagan falta.
pub fn add_all(tracks: Vec<LinkTrack>) -> Vec<Request> {
    add_all_at(tracks, false)
}

/// Igual que `add_all`, eligiendo si van a continuación o al final de la cola.
pub fn add_all_at(mut tracks: Vec<LinkTrack>, end: bool) -> Vec<Request> {
    if tracks.len() < 2 {
        let one = tracks.pop().map(|track| Request::Add { track, end });
        return one.into_iter().collect();
    }
    let mut groups: Vec<Vec<LinkTrack>> = vec![];
    let mut size = GROUP;
    for track in tracks {
        let length = serde_json::to_string(&track).map_or(0, |text| text.len() + 1);
        if size + length > GROUP {
            groups.push(vec![]);
            size = 0;
        }
        size += length;
        if let Some(group) = groups.last_mut() {
            group.push(track);
        }
    }
    groups
        .into_iter()
        .map(|tracks| Request::AddMany { tracks, end })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn uses_the_names_the_server_expects() {
        let json = |r: &Request| serde_json::to_string(r).expect("json");
        assert_eq!(json(&Request::Play), r#"{"t":"play"}"#);
        assert_eq!(
            json(&Request::Seek { position_ms: 5 }),
            r#"{"t":"seek","positionMs":5}"#
        );
        let mode = Request::Mode {
            mode: Mode::One,
            player: None,
        };
        assert_eq!(json(&mode), r#"{"t":"mode","mode":"one","player":null}"#);
    }

    #[test]
    fn a_long_list_travels_in_small_messages() {
        let track = |n: usize| LinkTrack {
            title: format!("Canción {n}"),
            artists: vec!["Artista".repeat(8)],
            ..LinkTrack::default()
        };
        assert!(matches!(add_all(vec![track(1)])[..], [Request::Add { .. }]));
        let requests = add_all((0..100).map(track).collect());
        let mut total = 0;
        for request in &requests {
            let text = serde_json::to_string(request).expect("json");
            assert!(text.len() < 4_096 && text.starts_with(r#"{"t":"addMany""#));
            if let Request::AddMany { tracks, .. } = request {
                total += tracks.len();
            }
        }
        assert_eq!(total, 100);
    }

    #[test]
    fn reads_what_the_server_sends() {
        let text = r#"{"t":"state","mode":"all","player":"a","queue":[{"id":"s1","track":{"title":"T","artists":[],"album":null,"durationMs":null,"coverUrl":null,"videoId":null,"audiusId":null},"by":{"id":"a","name":"Ana","photo":null}}],"current":"s1","playing":true,"positionMs":0,"at":1766784000000,"members":[{"id":"a","name":"Ana","photo":null,"host":true}],"now":1766784000500}"#;
        let Ok(Incoming::State(state)) = serde_json::from_str(text) else {
            panic!("estado");
        };
        assert_eq!(state.queue[0].by.name, "Ana");
    }
}
