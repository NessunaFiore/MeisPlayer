//! Contenido navegable: secciones de pistas y colecciones.

use serde::{Deserialize, Serialize};
use ts_rs::TS;

use super::Track;

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize, TS)]
#[serde(rename_all = "lowercase")]
#[ts(export)]
pub enum CollectionKind {
    Playlist,
    Album,
    Artist,
    Mood,
    /// Radio o mezcla: se reproduce al abrirla.
    Mix,
    /// Artista del que solo se sabe el nombre: su página se busca al abrirlo.
    Search,
}

#[derive(Debug, Clone, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct Collection {
    pub id: String,
    pub params: Option<String>,
    pub kind: CollectionKind,
    pub title: String,
    pub subtitle: String,
    pub cover_url: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, TS)]
#[serde(tag = "type", rename_all = "lowercase")]
#[ts(export)]
pub enum Entry {
    Track { track: Track },
    Collection { collection: Collection },
}

#[derive(Debug, Clone, Default, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct Section {
    /// Título tal como lo entrega el origen.
    pub title: String,
    /// Clave i18n cuando la sección la genera la aplicación.
    pub title_key: Option<String>,
    pub items: Vec<Entry>,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct Page {
    pub title: Option<String>,
    pub subtitle: Option<String>,
    pub cover_url: Option<String>,
    /// Portada ancha de un artista.
    pub banner_url: Option<String>,
    /// Biografía de un artista.
    pub description: Option<String>,
    pub sections: Vec<Section>,
    /// Token para seguir trayendo bloques en playlists largas.
    pub continuation: Option<String>,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct PageChunk {
    pub items: Vec<Entry>,
    pub continuation: Option<String>,
}
