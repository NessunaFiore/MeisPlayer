//! Mensajes entre los dos dispositivos. Los mismos nombres están en la app de Android.

use serde::{Deserialize, Serialize};
use ts_rs::TS;

use crate::model::RepeatMode;

/// Canción tal como viaja: sin rutas ni datos del equipo.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase", default)]
#[ts(export)]
pub struct LinkTrack {
    pub title: String,
    pub artists: Vec<String>,
    pub album: Option<String>,
    pub duration_ms: Option<u32>,
    pub cover_url: Option<String>,
    /// Identificador de YouTube, si lo tiene.
    pub video_id: Option<String>,
}

#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase", default)]
#[ts(export)]
pub struct Playback {
    pub track: Option<LinkTrack>,
    pub playing: bool,
    pub loading: bool,
    pub position_ms: u32,
    pub duration_ms: Option<u32>,
    pub volume: f32,
    #[serde(default)]
    pub shuffle: bool,
    #[serde(default)]
    pub repeat: RepeatMode,
    /// Dirección de la party que tiene abierta.
    pub party: Option<String>,
    /// Cuánto lleva callado; así se sabe cuál de los dos sonó el último.
    #[serde(skip_serializing_if = "Option::is_none")]
    #[ts(skip)]
    pub idle_ms: Option<u64>,
}

impl Playback {
    pub fn sounds(&self) -> bool {
        self.playing || self.loading
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub enum Action {
    Play,
    Pause,
    Next,
    Previous,
    /// Milisegundos.
    Seek,
    /// De 0 a 1.
    Volume,
    /// Posición dentro de las siguientes; 0 es la próxima.
    Jump,
    /// Quita la canción en esa posición dentro de las siguientes.
    Remove,
    /// Alterna aleatorio.
    Shuffle,
    /// Cambia el modo de repetición.
    Repeat,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct WrappedSyncEntry {
    pub track: LinkTrack,
    pub plays: u32,
    pub duration_ms: u64,
}

/// Una lista del teléfono, sin sus canciones. La huella cambia con cualquier cambio.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ListInfo {
    pub id: i64,
    pub name: String,
    pub favorites: bool,
    #[serde(default)]
    pub source: Option<String>,
    pub digest: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "type", rename_all = "camelCase")]
pub enum Message {
    Hello {
        name: String,
    },
    Ping,
    State {
        playback: Playback,
    },
    /// Lo que sonará después.
    Upcoming {
        tracks: Vec<LinkTrack>,
    },
    Command {
        action: Action,
        #[serde(default)]
        value: Option<f64>,
    },
    /// "Reproduce esto tú": la actual va primera.
    #[serde(rename_all = "camelCase")]
    Transfer {
        tracks: Vec<LinkTrack>,
        position_ms: u32,
        playing: bool,
    },
    /// Que suenen a continuación.
    Enqueue {
        tracks: Vec<LinkTrack>,
    },
    /// "Pásame lo que tienes".
    Pull,
    /// No se encontró ninguna de las canciones recibidas.
    Refused,
    /// Resumen anual (`quarter = 0`) o trimestral (`1..=4`) de escucha en la PC para Wrapped.
    WrappedSync {
        year: i32,
        #[serde(default)]
        quarter: u8,
        entries: Vec<WrappedSyncEntry>,
    },
    /// Las listas que tiene el teléfono. `first`: acaba de conectarse.
    ListIndex {
        first: bool,
        lists: Vec<ListInfo>,
    },
    /// El PC pide las canciones de estas listas.
    ListWant {
        ids: Vec<i64>,
    },
    /// Canciones de una lista del teléfono, por partes, con la clave que usa para cada una.
    ListTracks {
        id: i64,
        digest: String,
        last: bool,
        tracks: Vec<LinkTrack>,
        keys: Vec<String>,
    },
    /// Cambios para una lista del teléfono; con `id` 0, es una nueva.
    ListPatch {
        token: u32,
        id: i64,
        name: String,
        source: Option<String>,
        drop: Vec<String>,
        add: Vec<LinkTrack>,
        /// Claves en su orden final; "+0" es la primera añadida.
        order: Vec<String>,
        last: bool,
    },
    /// Clave de cada canción añadida: nula si no se encontró y vacía si hay que reintentar.
    ListApplied {
        token: u32,
        id: i64,
        before: String,
        digest: String,
        keys: Vec<Option<String>>,
    },
    /// La lista se borró en el PC.
    ListDrop {
        id: i64,
    },
    /// La clave del buzón, para igualarse también cuando este equipo esté apagado.
    Mailbox {
        key: String,
    },
    /// Pide al teléfono abrir Wrapped.
    OpenWrapped {
        year: i32,
    },
}

/// Del PC al teléfono. `echo` devuelve su reto: demuestra que la respuesta es de ahora.
#[derive(Serialize, Deserialize)]
pub struct Down {
    pub echo: String,
    pub sid: String,
    pub seq: u64,
    pub message: Message,
}

/// Del teléfono al PC, dentro de la conexión `sid` y siempre en orden creciente.
#[derive(Serialize, Deserialize)]
pub struct Up {
    pub sid: String,
    pub seq: u64,
    pub message: Message,
}

#[derive(Serialize, Deserialize)]
pub struct Challenge {
    pub challenge: String,
}

#[derive(Serialize, Deserialize)]
pub struct PairRequest {
    pub device: String,
    /// Sal de la clave derivada del código, en base64.
    pub salt: String,
    pub r#box: String,
}

#[derive(Serialize, Deserialize)]
pub struct Named {
    pub name: String,
}

#[derive(Serialize, Deserialize)]
pub struct Paired {
    pub id: String,
    pub name: String,
    pub key: String,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn uses_the_names_the_phone_expects() {
        let transfer = Message::Transfer {
            tracks: vec![],
            position_ms: 5,
            playing: true,
        };
        assert_eq!(
            serde_json::to_string(&transfer).expect("json"),
            r#"{"type":"transfer","tracks":[],"positionMs":5,"playing":true}"#
        );
        let command = r#"{"type":"command","action":"seek","value":1200}"#;
        assert_eq!(
            serde_json::from_str::<Message>(command).expect("message"),
            Message::Command {
                action: Action::Seek,
                value: Some(1200.0)
            }
        );
        let index = r#"{"type":"listIndex","first":true,"lists":[{"id":1,"name":"favorites","favorites":true,"source":null,"digest":"a"}]}"#;
        assert!(matches!(
            serde_json::from_str::<Message>(index).expect("index"),
            Message::ListIndex { first: true, lists } if lists[0].favorites
        ));
        let applied = r#"{"type":"listApplied","token":3,"id":9,"before":"a","digest":"b","keys":["k",null,""]}"#;
        assert!(serde_json::from_str::<Message>(applied).is_ok());
        let patch = Message::ListPatch {
            token: 3,
            id: 0,
            name: "Viaje".to_owned(),
            source: None,
            drop: vec!["k".to_owned()],
            add: vec![],
            order: vec!["+0".to_owned()],
            last: true,
        };
        assert_eq!(
            serde_json::to_string(&patch).expect("json"),
            r#"{"type":"listPatch","token":3,"id":0,"name":"Viaje","source":null,"drop":["k"],"add":[],"order":["+0"],"last":true}"#
        );
        let state = r#"{"type":"state","playback":{"playing":true,"track":{"title":"A"}}}"#;
        assert!(serde_json::from_str::<Message>(state).is_ok());
    }
}
