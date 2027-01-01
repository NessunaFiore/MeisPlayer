use serde::{Deserialize, Serialize};
use ts_rs::TS;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, TS)]
#[serde(rename_all = "lowercase")]
#[ts(export)]
pub enum Language {
    Es,
    En,
    Pt,
    It,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, TS)]
#[serde(rename_all = "lowercase")]
#[ts(export)]
pub enum ThemeId {
    Rosa,
    Light,
    /// "Negro Noche". Absorbe los antiguos "oscuro" y "escala de negros".
    #[serde(alias = "dark", alias = "negros")]
    Amoled,
    Cafe,
    Blancos,
    Custom,
}

/// Apariencia completa de la app. Cambiarla exige reabrir la ventana.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, TS)]
#[serde(rename_all = "lowercase")]
#[ts(export)]
pub enum Skin {
    Standard,
    Vinyl,
    Cd,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, TS)]
#[serde(rename_all = "lowercase")]
#[ts(export)]
pub enum FontChoice {
    System,
    Minecraft,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase", default)]
#[ts(export)]
pub struct Settings {
    /// `None` hasta que se elige en el primer arranque.
    pub language: Option<Language>,
    pub theme: ThemeId,
    pub skin: Skin,
    pub custom_primary: String,
    pub custom_secondary: String,
    pub font: FontChoice,
    /// Límite de la caché de audio en MB (tope 2048).
    pub cache_limit_mb: u32,
    pub youtube_music_enabled: bool,
    /// Al sonar la última canción, añadir otras parecidas.
    pub auto_queue: bool,
    /// Guardar lo escuchado para las recomendaciones locales.
    pub history_enabled: bool,
    /// Anotar lo escuchado en el historial de YouTube Music.
    pub youtube_history: bool,
    /// Renovar la sesión sola, sin mostrar la ventana de Google.
    pub auto_renew_session: bool,
    /// Buscar en internet las letras que no estén en el equipo.
    pub lyrics_online: bool,
    /// Cerrar la ventana la deja junto al reloj.
    pub close_to_tray: bool,
    pub notifications: bool,
    pub discord: bool,
    pub discord_hide_title: bool,
    pub discord_lyrics: bool,
    /// Dejar que un teléfono vinculado se conecte por la red local.
    pub link_enabled: bool,
    /// Buscar una versión nueva al abrir.
    pub auto_update_check: bool,
    /// Descargarla también; instalarla se decide con un botón.
    pub auto_update: bool,
}

impl Settings {
    /// Las parecidas salen de YouTube Music: sin él no se buscan.
    pub fn extends_queue(&self) -> bool {
        self.auto_queue && self.youtube_music_enabled
    }
}

impl Default for Settings {
    fn default() -> Self {
        Self {
            language: None,
            theme: ThemeId::Rosa,
            skin: Skin::Standard,
            custom_primary: "#F044A8".to_owned(),
            custom_secondary: "#16111B".to_owned(),
            font: FontChoice::System,
            cache_limit_mb: crate::cache::DEFAULT_LIMIT_MB,
            youtube_music_enabled: true,
            auto_queue: true,
            history_enabled: true,
            youtube_history: true,
            auto_renew_session: true,
            lyrics_online: false,
            close_to_tray: true,
            notifications: true,
            discord: true,
            discord_hide_title: false,
            discord_lyrics: false,
            link_enabled: false,
            auto_update_check: true,
            auto_update: true,
        }
    }
}

#[derive(Debug, Default, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct SettingsPatch {
    #[ts(optional)]
    pub language: Option<Language>,
    #[ts(optional)]
    pub theme: Option<ThemeId>,
    #[ts(optional)]
    pub skin: Option<Skin>,
    #[ts(optional)]
    pub custom_primary: Option<String>,
    #[ts(optional)]
    pub custom_secondary: Option<String>,
    #[ts(optional)]
    pub font: Option<FontChoice>,
    #[ts(optional)]
    pub cache_limit_mb: Option<u32>,
    #[ts(optional)]
    pub youtube_music_enabled: Option<bool>,
    #[ts(optional)]
    pub auto_queue: Option<bool>,
    #[ts(optional)]
    pub history_enabled: Option<bool>,
    #[ts(optional)]
    pub youtube_history: Option<bool>,
    #[ts(optional)]
    pub auto_renew_session: Option<bool>,
    #[ts(optional)]
    pub lyrics_online: Option<bool>,
    #[ts(optional)]
    pub close_to_tray: Option<bool>,
    #[ts(optional)]
    pub notifications: Option<bool>,
    #[ts(optional)]
    pub discord: Option<bool>,
    #[ts(optional)]
    pub discord_hide_title: Option<bool>,
    #[ts(optional)]
    pub discord_lyrics: Option<bool>,
    #[ts(optional)]
    pub link_enabled: Option<bool>,
    #[ts(optional)]
    pub auto_update_check: Option<bool>,
    #[ts(optional)]
    pub auto_update: Option<bool>,
}
