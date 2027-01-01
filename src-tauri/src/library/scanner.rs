//! Recorre las carpetas vigiladas y lee solo los archivos nuevos o cambiados.

use std::collections::HashSet;
use std::path::{Path, PathBuf};
use std::sync::Arc;

use serde_json::json;
use tokio::task::JoinSet;

use super::covers;
use super::repo::{self, Entry};
use super::walk::{lower, seconds, walk};
use crate::db::Db;
use crate::error::{AppError, AppResult};
use crate::events::EventSink;

const WORKERS: usize = 6;
const BATCH: usize = 100;

/// La carpeta vigilada que contiene `file`, con la ruta del archivo tal como la daría un recorrido.
fn owner(folders: &[String], file: &Path) -> Option<(String, PathBuf)> {
    let folder = folders
        .iter()
        .find(|f| lower(file).starts_with(lower(Path::new(f))))?;
    let depth = Path::new(folder).components().count();
    let inside: PathBuf = file.components().skip(depth).collect();
    Some((folder.clone(), Path::new(folder).join(inside)))
}

/// Etiquetas, duración y portada de un archivo.
pub async fn read(path: &str, folder: &str, mtime: i64, covers_dir: &Path) -> AppResult<Entry> {
    let file = PathBuf::from(path);
    let probe = crate::ffmpeg::probe(&file).await?;
    let stem = file.file_stem().map(|s| s.to_string_lossy().into_owned());
    let album = probe.album.unwrap_or_default();
    let artist = probe.artist.unwrap_or_default();
    let album_artist = probe.album_artist.unwrap_or_default();
    // Sin álbum, cada archivo tiene su propia portada.
    let cover_key = if album.is_empty() {
        covers::key(path, "")
    } else {
        let owner = if album_artist.is_empty() {
            &artist
        } else {
            &album_artist
        };
        covers::key(&album, owner)
    };
    covers::forget(covers_dir, &cover_key);
    // Una portada que falla no puede dejar la canción fuera de la biblioteca.
    if let Err(error) = covers::ensure(covers_dir, &cover_key, &file).await {
        tracing::warn!(code = error.code(), "portada no extraída");
    }
    Ok(Entry {
        path: path.to_owned(),
        folder: folder.to_owned(),
        title: probe.title.or(stem).unwrap_or_default(),
        artist,
        album,
        album_artist,
        track_no: probe.track_no,
        duration_ms: probe.duration_ms.unwrap_or(0),
        mtime,
        cover_key,
    })
}

pub struct Scanner {
    db: Db,
    covers: PathBuf,
    sink: Arc<dyn EventSink>,
    /// Un solo recorrido a la vez.
    busy: tokio::sync::Mutex<()>,
}

impl Scanner {
    pub fn new(db: Db, covers: PathBuf, sink: Arc<dyn EventSink>) -> Self {
        Self {
            db,
            covers,
            sink,
            busy: tokio::sync::Mutex::new(()),
        }
    }

    fn progress(&self, folder: &str, scanned: usize, total: usize) {
        let payload = json!({ "folder": folder, "scanned": scanned, "total": total, "done": false, "failed": 0 });
        self.sink.emit("library://scan", payload);
    }

    fn finished(&self, folder: &str, total: usize, failed: usize) {
        let payload = json!({ "folder": folder, "scanned": total, "total": total, "done": true, "failed": failed });
        self.sink.emit("library://scan", payload);
    }

    /// Una canción recién descargada entra en la biblioteca. Si su carpeta no estaba, se añade entera.
    pub async fn include(&self, folder: String, file: PathBuf) -> AppResult<()> {
        let folders = self.db.call(repo::folders).await?;
        let Some((folder, file)) = owner(&folders, &file) else {
            let new = folder.clone();
            self.db.call(move |c| repo::add_folder(c, &new)).await?;
            return self.scan(folder).await;
        };
        let _busy = self.busy.lock().await;
        let mtime = seconds(std::fs::metadata(&file).and_then(|m| m.modified()));
        let entry = read(&file.to_string_lossy(), &folder, mtime, &self.covers).await?;
        self.db
            .call(move |c| {
                // Volver a descargarla es quererla otra vez en la biblioteca.
                repo::restore(c, &entry.path)?;
                repo::upsert(c, &[entry])
            })
            .await?;
        self.finished(&folder, 1, 0);
        Ok(())
    }

    pub async fn scan_all(&self) -> AppResult<()> {
        for folder in self.db.call(repo::folders).await? {
            self.scan(folder).await?;
        }
        Ok(())
    }

    pub async fn scan(&self, folder: String) -> AppResult<()> {
        let _busy = self.busy.lock().await;
        let root = PathBuf::from(&folder);
        // Una unidad desconectada no debe vaciar la biblioteca.
        if !root.is_dir() {
            return Ok(());
        }
        let mut count = (0, 0);
        let result = self.index(&folder, root, &mut count).await;
        // Salga bien o mal, la pantalla tiene que saber que terminó.
        self.finished(&folder, count.0, count.1);
        result
    }

    /// Anota en `(total, failed)` cuántas canciones había que leer y cuántas no se pudo.
    async fn index(
        &self,
        folder: &str,
        root: PathBuf,
        (total, failed): &mut (usize, usize),
    ) -> AppResult<()> {
        let found = tokio::task::spawn_blocking(move || walk(&root))
            .await
            .map_err(|e| AppError::Internal(e.to_string()))?;
        let known = self.db.call(repo::known).await?;
        let excluded = self.db.call(repo::excluded).await?;

        let gone = found.gone(folder, &known);
        self.db.call(move |c| repo::remove(c, &gone)).await?;

        let changed: Vec<(String, i64)> = found
            .songs
            .into_iter()
            .filter(|(path, mtime)| {
                !excluded.contains(path) && known.get(path).map(|(_, m)| m) != Some(mtime)
            })
            .collect();
        *total = changed.len();
        let mut waiting = changed.into_iter();
        let mut running = JoinSet::new();
        let mut batch = Vec::new();
        let mut scanned = 0;
        if *total > 0 {
            self.progress(folder, 0, *total);
        }
        loop {
            while running.len() < WORKERS {
                let Some((path, mtime)) = waiting.next() else {
                    break;
                };
                let (folder, covers) = (folder.to_owned(), self.covers.clone());
                running.spawn(async move { read(&path, &folder, mtime, &covers).await });
            }
            let Some(result) = running.join_next().await else {
                break;
            };
            scanned += 1;
            match result {
                Ok(Ok(entry)) => batch.push(entry),
                Ok(Err(error)) => {
                    *failed += 1;
                    tracing::warn!(code = error.code(), "archivo de audio ilegible");
                }
                Err(error) => {
                    *failed += 1;
                    tracing::warn!(%error, "lectura interrumpida");
                }
            }
            if batch.len() >= BATCH || scanned == *total {
                let ready = std::mem::take(&mut batch);
                self.db.call(move |c| repo::upsert(c, &ready)).await?;
            }
            // Cada pocas canciones, para que la barra avance a la vista.
            if scanned % 5 == 0 && scanned < *total {
                self.progress(folder, scanned, *total);
            }
        }
        self.backfill(folder).await
    }

    /// Las pistas heredadas de v5 pueden no tener miniatura todavía.
    async fn backfill(&self, folder: &str) -> AppResult<()> {
        let entries = self.db.call(repo::all).await?;
        let mut seen = HashSet::new();
        let pending: Vec<(String, PathBuf)> = entries
            .into_iter()
            .filter(|e| e.folder == folder && !e.cover_key.is_empty())
            .filter(|e| seen.insert(e.cover_key.clone()))
            .filter(|e| !covers::settled(&self.covers, &e.cover_key))
            .map(|e| (e.cover_key, PathBuf::from(e.path)))
            .collect();
        let total = pending.len();
        let mut waiting = pending.into_iter();
        let mut running = JoinSet::new();
        let mut done = 0;
        loop {
            while running.len() < WORKERS {
                let Some((key, audio)) = waiting.next() else {
                    break;
                };
                let dir = self.covers.clone();
                running.spawn(async move { covers::ensure(&dir, &key, &audio).await });
            }
            if running.join_next().await.is_none() {
                return Ok(());
            }
            done += 1;
            if done % BATCH == 0 {
                self.progress(folder, done, total);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn finds_the_watched_folder_of_a_download() {
        let folders = [r"C:\Musica".to_owned()];
        let found = owner(&folders, Path::new(r"c:\musica\Nuevas\a.mp3")).expect("dentro");
        assert_eq!(found.0, folders[0]);
        assert_eq!(found.1, Path::new(r"C:\Musica\Nuevas\a.mp3"));
        // Un nombre parecido no es la misma carpeta.
        assert!(owner(&folders, Path::new(r"C:\Musica 2\a.mp3")).is_none());
    }

    #[derive(Default)]
    struct Notices(std::sync::Mutex<Vec<serde_json::Value>>);

    impl EventSink for Notices {
        fn emit(&self, _: &str, payload: serde_json::Value) {
            self.0.lock().expect("avisos").push(payload);
        }
    }

    #[tokio::test]
    async fn a_failed_scan_says_it_ended() {
        let root = std::env::temp_dir().join(format!("meis-scan-{}", std::process::id()));
        std::fs::create_dir_all(&root).expect("carpeta");
        let db = Db::open(&root.join("test.db")).expect("db");
        let broken = |c: &mut rusqlite::Connection| Ok(c.execute_batch("DROP TABLE tracks")?);
        db.call(broken).await.expect("romper");
        let notices = Arc::new(Notices::default());
        let scanner = Scanner::new(db, root.clone(), notices.clone());
        let result = scanner.scan(root.to_string_lossy().into_owned()).await;
        let _ = std::fs::remove_dir_all(&root);
        assert!(result.is_err());
        let heard = notices.0.lock().expect("avisos");
        assert_eq!(heard.last().expect("aviso")["done"], true);
    }
}
