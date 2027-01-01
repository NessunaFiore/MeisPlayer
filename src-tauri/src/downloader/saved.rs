//! Qué canciones en línea ya tienen su archivo, para oírlas sin conexión.

use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, MutexGuard, PoisonError};

use rusqlite::Connection;

use crate::error::AppResult;
use crate::model::{Batch, Song};

#[derive(Default)]
pub struct SavedFiles(Mutex<HashMap<String, PathBuf>>);

impl SavedFiles {
    /// Lo que recuerdan el historial y la lista de descargas.
    pub fn load(connection: &mut Connection, batch: &Batch) -> AppResult<Self> {
        let mut files = HashMap::new();
        let mut statement = connection.prepare(
            "SELECT song, path FROM downloads WHERE NOT failed AND path <> '' ORDER BY id",
        )?;
        let rows =
            statement.query_map([], |r| Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?)))?;
        for row in rows {
            let (song, path) = row?;
            let song: Song = serde_json::from_str(&song).unwrap_or_default();
            if let Some(id) = song.video_id {
                files.insert(id, PathBuf::from(path));
            }
        }
        for job in &batch.jobs {
            if let (Some(id), Some(path)) = (&job.song.video_id, &job.path) {
                files.insert(id.clone(), PathBuf::from(path));
            }
        }
        Ok(Self(Mutex::new(files)))
    }

    fn lock(&self) -> MutexGuard<'_, HashMap<String, PathBuf>> {
        self.0.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn insert(&self, video_id: &str, path: &Path) {
        self.lock().insert(video_id.to_owned(), path.to_owned());
    }

    /// De qué canción en línea salió un archivo.
    pub fn video_of(&self, file: &Path) -> Option<String> {
        let files = self.lock();
        let found = files.iter().find(|(_, path)| path.as_path() == file);
        found.map(|(id, _)| id.clone())
    }

    /// El archivo, si sigue en su sitio.
    pub fn get(&self, video_id: &str) -> Option<PathBuf> {
        self.lock().get(video_id).filter(|p| p.is_file()).cloned()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_deleted_file_is_not_offered() {
        let path = std::env::temp_dir().join(format!("meis-saved-{}.mp3", std::process::id()));
        std::fs::write(&path, b"x").expect("archivo");
        let files = SavedFiles::default();
        files.insert("a", &path);
        assert_eq!(files.get("a"), Some(path.clone()));
        assert_eq!(files.video_of(&path).as_deref(), Some("a"));
        std::fs::remove_file(path).expect("borrar");
        assert_eq!(files.get("a"), None);
    }
}
