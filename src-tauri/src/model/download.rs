use serde::{Deserialize, Serialize};
use ts_rs::TS;

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize, TS)]
#[serde(rename_all = "lowercase")]
#[ts(export)]
pub enum AudioFormat {
    #[default]
    Mp3,
    M4a,
}

impl AudioFormat {
    pub fn extension(self) -> &'static str {
        match self {
            Self::Mp3 => "mp3",
            Self::M4a => "m4a",
        }
    }
}

/// De dónde salió la canción: decide cómo se completan sus datos.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize, TS)]
#[serde(rename_all = "lowercase")]
#[ts(export)]
pub enum Origin {
    #[default]
    Spotify,
    Youtube,
    Search,
}

#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase", default)]
#[ts(export)]
pub struct Song {
    pub title: String,
    /// Vacío si la página pública no lo dio.
    pub artist: String,
    pub album: String,
    pub year: String,
    pub duration_ms: u32,
    pub cover_url: Option<String>,
    pub video_id: Option<String>,
    /// Enlace de origen, para volver a descargar.
    pub link: String,
    pub origin: Origin,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize, TS)]
#[serde(rename_all = "lowercase")]
#[ts(export)]
pub enum JobStatus {
    #[default]
    Pending,
    Downloading,
    Converting,
    Done,
    /// Ya estaba en la carpeta.
    Skipped,
    Failed,
}

/// Lista de la biblioteca que se va llenando con lo descargado.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct ListRef {
    pub id: String,
    pub name: String,
}

#[derive(Debug, Clone, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct Job {
    pub id: u32,
    pub song: Song,
    #[serde(default)]
    pub list: Option<ListRef>,
    pub selected: bool,
    /// Se pidió con «Descargar» fuera de la pestaña: baja sin esperar al resto de la lista.
    #[serde(default)]
    pub direct: bool,
    pub status: JobStatus,
    pub percent: u8,
    /// Código de error, traducido por la interfaz.
    pub reason: Option<String>,
    pub path: Option<String>,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase", default)]
#[ts(export)]
pub struct DownloadOptions {
    pub format: AudioFormat,
    pub folder: String,
    pub lyrics: bool,
}

#[derive(Debug, Clone, Default, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase", default)]
#[ts(export)]
pub struct Batch {
    pub jobs: Vec<Job>,
    pub options: DownloadOptions,
    pub running: bool,
    pub paused: bool,
    /// La descarga en curso solo incluye las pedidas directamente.
    pub direct: bool,
}

#[derive(Debug, Clone, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct DownloadRecord {
    #[ts(type = "number")]
    pub id: i64,
    pub song: Song,
    pub format: AudioFormat,
    pub path: String,
    pub failed: bool,
    pub reason: String,
    /// ISO 8601.
    pub date: String,
    /// Se descargó, pero el archivo ya no está.
    pub missing: bool,
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize, TS)]
#[serde(rename_all = "lowercase")]
#[ts(export)]
pub enum SpotifyMode {
    /// Página pública: sin claves, hasta 100 canciones por lista.
    #[default]
    Public,
    Api,
}

#[derive(Debug, Clone, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct SpotifyStatus {
    pub mode: SpotifyMode,
    pub has_keys: bool,
    pub authorized: bool,
}
