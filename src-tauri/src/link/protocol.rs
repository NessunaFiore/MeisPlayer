//! Mensajes entre los dos dispositivos. Los mismos nombres están en la app de Android.

use serde::{Deserialize, Serialize};
use ts_rs::TS;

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
    /// Dirección de la party que tiene abierta.
    pub party: Option<String>,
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
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct WrappedSyncEntry {
    pub track: LinkTrack,
    pub plays: u32,
    pub duration_ms: u64,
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
        let state = r#"{"type":"state","playback":{"playing":true,"track":{"title":"A"}}}"#;
        assert!(serde_json::from_str::<Message>(state).is_ok());
    }
}
