use serde::{Deserialize, Serialize};
use ts_rs::TS;

/// Un canal de YouTube de la cuenta: el personal o uno de marca.
#[derive(Debug, Clone, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct Profile {
    /// Vacío para el canal principal de la cuenta.
    pub id: String,
    pub name: String,
    pub byline: String,
    pub photo_url: Option<String>,
    pub selected: bool,
}
