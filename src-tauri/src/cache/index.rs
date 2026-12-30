//! Archivos de audio completos en disco, indexados en SQLite.

use std::collections::HashSet;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use rusqlite::{params, OptionalExtension};
use serde::Serialize;
use ts_rs::TS;

use super::limits::clamp_limit_mb;
use super::lru::{evictions, Candidate};
use crate::db::Db;
use crate::error::AppResult;

#[derive(Debug, Clone)]
pub struct Entry {
    pub path: PathBuf,
    pub mime: String,
    pub size: u64,
}

#[derive(Debug, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct CacheStats {
    #[ts(type = "number")]
    pub used_bytes: u64,
    pub limit_mb: u32,
}

pub struct AudioCache {
    db: Db,
    dir: PathBuf,
    limit_mb: AtomicU32,
}

fn now_ms() -> i64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |time| time.as_millis() as i64)
}

impl AudioCache {
    pub fn new(db: Db, dir: PathBuf, limit_mb: u32) -> AppResult<Self> {
        std::fs::create_dir_all(&dir)?;
        // Las descargas a medias de la sesión anterior no sirven.
        for file in std::fs::read_dir(&dir)?.flatten() {
            if file.path().extension().is_some_and(|ext| ext == "part") {
                if let Err(error) = std::fs::remove_file(file.path()) {
                    tracing::warn!(%error, "no se pudo borrar un parcial");
                }
            }
        }
        Ok(Self {
            db,
            dir,
            limit_mb: AtomicU32::new(clamp_limit_mb(limit_mb)),
        })
    }

    pub fn set_limit(&self, limit_mb: u32) {
        self.limit_mb
            .store(clamp_limit_mb(limit_mb), Ordering::Relaxed);
    }

    fn limit_bytes(&self) -> u64 {
        u64::from(self.limit_mb.load(Ordering::Relaxed)) * 1024 * 1024
    }

    pub fn part_path(&self, key: &str) -> PathBuf {
        self.dir.join(format!("{key}.part"))
    }

    pub fn final_path(&self, key: &str) -> PathBuf {
        self.dir.join(format!("{key}.audio"))
    }

    /// Solo devuelve archivos cuyo tamaño coincide con el registrado.
    pub async fn get(&self, key: &str) -> AppResult<Option<Entry>> {
        let owned = key.to_owned();
        let row: Option<(String, u64)> = self
            .db
            .call(move |c| {
                let row = c
                    .query_row(
                        "SELECT mime, size FROM audio_cache WHERE cache_key = ?1",
                        [&owned],
                        |r| Ok((r.get::<_, String>(0)?, r.get::<_, i64>(1)? as u64)),
                    )
                    .optional()?;
                c.execute(
                    "UPDATE audio_cache SET last_access = ?2 WHERE cache_key = ?1",
                    params![owned, now_ms()],
                )?;
                Ok(row)
            })
            .await?;
        let path = self.final_path(key);
        let actual = tokio::fs::metadata(&path).await.ok().map(|m| m.len());
        Ok(row
            .filter(|(_, size)| actual == Some(*size))
            .map(|(mime, size)| Entry { path, mime, size }))
    }

    /// Registra un archivo ya completo y aplica el límite.
    pub async fn commit(&self, key: &str, mime: &str, pinned: Vec<String>) -> AppResult<()> {
        let size = tokio::fs::metadata(self.final_path(key)).await?.len();
        let (key, mime) = (key.to_owned(), mime.to_owned());
        self.db
            .call(move |c| {
                c.execute(
                    "INSERT OR REPLACE INTO audio_cache VALUES(?1, ?1, ?2, ?3, ?4)",
                    params![key, mime, size as i64, now_ms()],
                )?;
                Ok(())
            })
            .await?;
        self.trim(pinned).await
    }

    pub async fn trim(&self, pinned: Vec<String>) -> AppResult<()> {
        let entries = self.entries().await?;
        let removed = evictions(entries, self.limit_bytes(), &pinned);
        self.remove(removed).await
    }

    pub async fn clear(&self, pinned: Vec<String>) -> AppResult<()> {
        let keys = self
            .entries()
            .await?
            .into_iter()
            .map(|e| e.key)
            .filter(|key| !pinned.contains(key))
            .collect();
        self.remove(keys).await
    }

    pub async fn stats(&self) -> AppResult<CacheStats> {
        let used_bytes = self.entries().await?.iter().map(|e| e.size).sum();
        Ok(CacheStats {
            used_bytes,
            limit_mb: self.limit_mb.load(Ordering::Relaxed),
        })
    }

    /// Claves cuya copia en disco sigue completa y lista para sonar sin internet.
    pub async fn cached_keys(&self) -> AppResult<HashSet<String>> {
        let entries = self.entries().await?;
        let mut keys = HashSet::with_capacity(entries.len());
        for entry in entries {
            let actual = tokio::fs::metadata(self.final_path(&entry.key))
                .await
                .ok()
                .map(|m| m.len());
            if actual == Some(entry.size) {
                keys.insert(entry.key);
            }
        }
        Ok(keys)
    }

    async fn entries(&self) -> AppResult<Vec<Candidate>> {
        self.db
            .call(|c| {
                let mut statement =
                    c.prepare("SELECT cache_key, size, last_access FROM audio_cache")?;
                let rows = statement.query_map([], |r| {
                    Ok(Candidate {
                        key: r.get(0)?,
                        size: r.get::<_, i64>(1)? as u64,
                        last_access: r.get(2)?,
                    })
                })?;
                Ok(rows.collect::<Result<Vec<_>, _>>()?)
            })
            .await
    }

    async fn remove(&self, keys: Vec<String>) -> AppResult<()> {
        for key in keys {
            // Un archivo en uso se conserva en el índice para el siguiente intento.
            match tokio::fs::remove_file(self.final_path(&key)).await {
                Ok(()) => {}
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
                Err(error) => {
                    tracing::warn!(%error, "no se pudo expulsar de la caché");
                    continue;
                }
            }
            self.db
                .call(move |c| {
                    c.execute("DELETE FROM audio_cache WHERE cache_key = ?1", [key])?;
                    Ok(())
                })
                .await?;
        }
        Ok(())
    }
}
