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
    /// La canción en línea que se descargó; sin vídeo conocido no hay pista.
    pub fn of_song(song: &super::Song) -> Option<Self> {
        let video_id = song.video_id.clone()?;
        Some(Self {
            id: format!("ytmusic:{video_id}"),
            source: TrackRef::Stream { video_id },
            title: song.title.clone(),
            artists: vec![song.artist.clone()],
            album: Some(song.album.clone()).filter(|a| !a.is_empty()),
            duration_ms: Some(song.duration_ms).filter(|d| *d > 0),
            cover_url: song.cover_url.clone(),
            cover_key: None,
        })
    }

    pub fn artist_line(&self) -> String {
        self.artists.join(", ")
    }
}
