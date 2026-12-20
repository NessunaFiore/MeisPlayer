//! Archivo Netscape temporal para yt-dlp: existe solo mientras vive el valor.

use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU32, Ordering};

use super::cookies::Jar;
use crate::error::AppResult;

static SERIAL: AtomicU32 = AtomicU32::new(0);

pub struct CookieFile(PathBuf);

impl CookieFile {
    /// Ruta libre dentro de la carpeta privada, sin crear el archivo.
    pub fn reserve(dir: &Path) -> AppResult<Self> {
        std::fs::create_dir_all(dir)?;
        let serial = SERIAL.fetch_add(1, Ordering::Relaxed);
        Ok(Self(
            dir.join(format!("ck-{}-{serial}.txt", std::process::id())),
        ))
    }

    pub fn create(dir: &Path, jar: &Jar) -> AppResult<Self> {
        let file = Self::reserve(dir)?;
        std::fs::write(&file.0, jar.to_netscape())?;
        Ok(file)
    }

    pub fn path(&self) -> &Path {
        &self.0
    }
}

impl Drop for CookieFile {
    fn drop(&mut self) {
        if let Err(error) = std::fs::remove_file(&self.0) {
            if error.kind() != std::io::ErrorKind::NotFound {
                tracing::warn!(%error, "no se pudo borrar un archivo de cookies temporal");
            }
        }
    }
}

/// Restos de un cierre brusco.
pub fn purge(dir: &Path) {
    if dir.exists() {
        if let Err(error) = std::fs::remove_dir_all(dir) {
            tracing::warn!(%error, "no se pudo limpiar la carpeta temporal de sesión");
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::session::cookies::fake_jar;

    #[test]
    fn disappears_on_drop_even_after_an_error() {
        let dir = std::env::temp_dir().join(format!("meis-ck-{}", std::process::id()));
        let path = {
            let file = CookieFile::create(&dir, &fake_jar()).expect("file");
            assert!(file.path().exists());
            file.path().to_owned()
        };
        assert!(!path.exists());
        purge(&dir);
        assert!(!dir.exists());
    }
}
