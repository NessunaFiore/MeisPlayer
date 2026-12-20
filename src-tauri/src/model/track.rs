use serde::{Deserialize, Serialize};
use ts_rs::TS;

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize, TS)]
#[serde(tag = "kind", rename_all = "lowercase")]
#[ts(export)]
pub enum TrackRef {
    Local {
        path: String,
    },
    Stream {
        #[serde(rename = "videoId")]
        #[ts(rename = "videoId")]
        video_id: String,
    },
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct Track {
    /// "local:<ruta>" o "ytmusic:<videoId>".
    pub id: String,
    #[serde(rename = "ref")]
    #[ts(rename = "ref")]
    pub source: TrackRef,
    pub title: String,
    pub artists: Vec<String>,
    pub album: Option<String>,
    pub duration_ms: Option<u32>,
    pub cover_url: Option<String>,
    pub cover_key: Option<String>,
}

impl Track {
    pub fn artist_line(&self) -> String {
        self.artists.join(", ")
    }
}
