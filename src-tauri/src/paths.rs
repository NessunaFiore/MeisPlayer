//! Todas las rutas de datos. `MEIS_DATA_DIR` permite aislar pruebas y ejecuciones.

use std::path::PathBuf;

use crate::error::{AppError, AppResult};

pub struct DataDir(PathBuf);

impl DataDir {
    pub fn resolve() -> AppResult<Self> {
        let root = match std::env::var_os("MEIS_DATA_DIR") {
            Some(custom) => PathBuf::from(custom),
            None => std::env::var_os("APPDATA")
                .map(|base| PathBuf::from(base).join(crate::channel::NAME))
                .ok_or(AppError::InvalidInput("APPDATA no está definido"))?,
        };
        std::fs::create_dir_all(&root)?;
        Ok(Self(root))
    }

    #[cfg(test)]
    pub fn at(root: PathBuf) -> AppResult<Self> {
        std::fs::create_dir_all(&root)?;
        Ok(Self(root))
    }

    pub fn database(&self) -> PathBuf {
        self.0.join("meisplayer.db")
    }

    pub fn root(&self) -> PathBuf {
        self.0.clone()
    }

    /// Miniaturas de álbum, compartidas con la versión 5.
    pub fn covers(&self) -> PathBuf {
        self.0.join("covers")
    }

    /// Fotos de artista, fuera de la caché de audio: nada las expulsa.
    pub fn artist_photos(&self) -> PathBuf {
        self.0.join("artist_photos")
    }

    pub fn playlist_covers(&self) -> PathBuf {
        self.0.join("playlist_covers")
    }

    /// Portadas de «Sin conexión» para los temas sin internet.
    pub fn web_covers(&self) -> PathBuf {
        self.0.join("web_covers")
    }

    /// Caché de herramientas (yt-dlp y Deno).
    pub fn downloads_temp(&self) -> PathBuf {
        self.root().join("tmp").join("downloads")
    }

    /// Claves y token de Spotify, cifrados.
    pub fn spotify(&self) -> PathBuf {
        self.root().join("spotify.bin")
    }

    pub fn lyrics(&self) -> PathBuf {
        self.root().join("lyrics")
    }

    pub fn tool_cache(&self) -> PathBuf {
        self.0.join("cache")
    }

    pub fn audio_cache(&self) -> PathBuf {
        self.0.join("cache").join("audio")
    }

    pub fn session(&self) -> PathBuf {
        self.0.join("session.bin")
    }

    /// Último canal usado: sobrevive al cierre de sesión.
    pub fn last_profile(&self) -> PathBuf {
        self.0.join("profile.bin")
    }

    /// Archivos de cookies de vida corta; se vacía al arrancar.
    pub fn session_temp(&self) -> PathBuf {
        self.0.join("tmp")
    }

    /// Perfil de WebView2 de la ventana de inicio de sesión.
    pub fn login_profile(&self) -> PathBuf {
        self.0.join("webview-login")
    }

    /// Teléfonos vinculados y sus claves, cifrados.
    pub fn links(&self) -> PathBuf {
        self.0.join("links.bin")
    }

    /// Grupo de sincronización y su secreto, cifrados.
    pub fn sync(&self) -> PathBuf {
        self.0.join("sync.bin")
    }

    pub fn logs(&self) -> PathBuf {
        self.0.join("logs")
    }
}
