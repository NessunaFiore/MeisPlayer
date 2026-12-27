//! Lo descargado pasa a la biblioteca y a su lista.

use std::path::{Path, PathBuf};

use serde_json::json;

use super::Downloads;
use crate::error::AppResult;
use crate::library::playlists;
use crate::model::{ListRef, Song, Track};

impl Downloads {
    /// La carpeta de descargas forma parte de la biblioteca. No retrasa la siguiente canción.
    pub(super) fn include(&self, folder: String, path: &str) {
        let (scanner, file) = (self.scanner.clone(), PathBuf::from(path));
        tauri::async_runtime::spawn(async move {
            if let Err(error) = scanner.include(folder, file).await {
                tracing::warn!(code = error.code(), "la descarga no entró en la biblioteca");
            }
        });
    }

    /// Recuerda dónde quedó la canción y la suma a su lista.
    pub(super) async fn keep(
        &self,
        song: &Song,
        list: Option<ListRef>,
        path: &str,
    ) -> AppResult<()> {
        let Some(track) = Track::of_song(song) else {
            return Ok(());
        };
        if let Some(id) = &song.video_id {
            self.saved.insert(id, Path::new(path));
        }
        let Some(list) = list else {
            return Ok(());
        };
        self.db
            .call(move |c| playlists::append(c, &list, &track))
            .await?;
        self.sink.emit("library://playlists", json!(null));
        Ok(())
    }
}
