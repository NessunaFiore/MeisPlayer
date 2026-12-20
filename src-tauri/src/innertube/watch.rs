//! Radio: la cola que YouTube Music propone a partir de una canción o mezcla.

use serde_json::json;

use super::client::Client;
use super::parse::{collect, panel_track};
use crate::error::AppResult;
use crate::model::Track;

impl Client {
    /// `playlist` es `RDAMVM<video>` para una canción o el id de una mezcla.
    pub async fn radio(&self, playlist: &str) -> AppResult<Vec<Track>> {
        let mut body = json!({
            "playlistId": playlist,
            "isAudioOnly": true,
            "params": "wAEB",
            "enablePersistentPlaylistPanel": true,
        });
        if let Some(video) = playlist.strip_prefix("RDAMVM") {
            body["videoId"] = json!(video);
        }
        let response = self.post("next", body, true).await?;
        let mut rows = Vec::new();
        collect(&response, &["playlistPanelVideoRenderer"], &mut rows);
        Ok(rows
            .into_iter()
            .filter_map(|(_, row)| panel_track(row))
            .collect())
    }
}
