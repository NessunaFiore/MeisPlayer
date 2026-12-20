//! Copias propias: las cargadas a mano y las traídas de internet.

use std::path::{Path, PathBuf};

use sha1::{Digest, Sha1};

use crate::model::Track;

pub struct Store {
    dir: PathBuf,
}

impl Store {
    pub fn new(dir: PathBuf) -> Self {
        Self { dir }
    }

    fn key(track: &Track) -> String {
        Sha1::digest(track.id.as_bytes())
            .iter()
            .take(10)
            .map(|b| format!("{b:02x}"))
            .collect()
    }

    pub fn manual(&self, track: &Track) -> PathBuf {
        self.dir.join(format!("{}.manual.lrc", Self::key(track)))
    }

    pub fn online(&self, track: &Track) -> PathBuf {
        self.dir.join(format!("{}.lrc", Self::key(track)))
    }

    pub fn write(&self, path: &Path, text: &str) -> std::io::Result<()> {
        std::fs::create_dir_all(&self.dir)?;
        std::fs::write(path, text)
    }
}
