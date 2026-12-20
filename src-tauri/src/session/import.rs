//! Formas de obtener cookies sin la ventana de inicio de sesión.

use std::path::Path;
use std::time::Duration;

use serde::Deserialize;

use super::cookie_file::CookieFile;
use super::cookies::{Cookie, Jar};
use super::vault;
use crate::error::{AppError, AppResult};

#[derive(Debug, Clone, Copy, Deserialize, ts_rs::TS)]
#[serde(rename_all = "lowercase")]
#[ts(export)]
pub enum Browser {
    Firefox,
    Edge,
    Chrome,
    Brave,
}

impl Browser {
    fn argument(self) -> &'static str {
        match self {
            Self::Firefox => "firefox",
            Self::Edge => "edge",
            Self::Chrome => "chrome",
            Self::Brave => "brave",
        }
    }
}

pub fn from_file(path: &Path) -> AppResult<Jar> {
    Ok(Jar::from_netscape(&std::fs::read_to_string(path)?))
}

/// yt-dlp vuelca todas las cookies del navegador; solo se conservan las de YouTube
/// y Google y el volcado se borra al salir de la función.
pub async fn from_browser(browser: Browser, temp: &Path) -> AppResult<Jar> {
    let dump = CookieFile::reserve(temp)?;
    let mut command = crate::process::command("yt-dlp")?;
    command
        .args(["--ignore-config", "--no-warnings", "--cookies-from-browser"])
        .arg(browser.argument())
        .arg("--cookies")
        .arg(dump.path())
        .args(["--simulate", "--flat-playlist", "--playlist-items", "0"])
        .arg("https://www.youtube.com/feed/trending");
    // La página puede fallar y aun así haber escrito el archivo.
    let output = crate::process::run(command, Duration::from_secs(60)).await?;
    match from_file(dump.path()) {
        Ok(jar) => Ok(jar),
        Err(_) => {
            tracing::warn!(code = ?output.status.code(), "el navegador no entregó cookies");
            Err(AppError::InvalidInput(
                "no se pudieron leer las cookies del navegador",
            ))
        }
    }
}

#[derive(Deserialize)]
struct LegacySession {
    #[serde(default)]
    cookies: Vec<Cookie>,
}

/// `yt_session.bin` de la versión 5: solo se lee.
pub fn from_v5(path: &Path) -> AppResult<Jar> {
    let session: LegacySession = serde_json::from_slice(&vault::read(path)?)?;
    Ok(Jar::new(session.cookies))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn imports_a_v5_session_without_touching_it() {
        let path = std::env::temp_dir().join(format!("meis-v5-{}.bin", std::process::id()));
        let json = r#"{"user_agent":"x","cookies":[
            {"name":"SAPISID","value":"a","domain":".youtube.com","path":"/","secure":true,"expires":1.9e9},
            {"name":"SID","value":"b","domain":".youtube.com"}]}"#;
        vault::write(&path, json.as_bytes()).expect("write");
        let before = std::fs::read(&path).expect("raw");
        assert!(from_v5(&path).expect("jar").is_signed_in());
        assert_eq!(std::fs::read(&path).expect("raw"), before);
        std::fs::remove_file(path).expect("clean");
    }
}
