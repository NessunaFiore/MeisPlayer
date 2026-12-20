//! Ajustes de la versión 5 instalada: idioma, carpeta y claves de Spotify.
//! Solo se lee su `config.json`; los valores nunca van al registro.

use std::path::{Path, PathBuf};

use rusqlite::params;
use serde_json::Value;

use super::AppState;
use crate::error::AppResult;
use crate::model::{AudioFormat, Language, SettingsPatch};

const MARK: &str = "legacy_config";

/// Con una carpeta de datos de prueba no se mira la instalación real.
fn folder() -> Option<PathBuf> {
    if let Some(custom) = std::env::var_os("MEIS_V5_DIR") {
        return Some(custom.into());
    }
    if std::env::var_os("MEIS_DATA_DIR").is_some() {
        return None;
    }
    let local = PathBuf::from(std::env::var_os("LOCALAPPDATA")?);
    Some(local.join("Programs").join("Mei's Player"))
}

pub fn uninstaller() -> Option<PathBuf> {
    folder()
        .map(|dir| dir.join("unins000.exe"))
        .filter(|file| file.is_file())
}

#[derive(Default, PartialEq)]
struct Old {
    language: Option<Language>,
    keys: Option<(String, String)>,
    api_mode: bool,
    folder: Option<String>,
    format: Option<AudioFormat>,
}

fn read(data: &Value) -> Old {
    let text = |key: &str| {
        data[key]
            .as_str()
            .map(str::trim)
            .filter(|v| !v.is_empty())
            .map(str::to_owned)
    };
    Old {
        language: match data["IDIOMA"].as_str() {
            Some("esp") => Some(Language::Es),
            Some("eng") => Some(Language::En),
            Some("prt") => Some(Language::Pt),
            Some("itl") => Some(Language::It),
            _ => None,
        },
        keys: text("CLIENT_ID").zip(text("CLIENT_SECRET")),
        api_mode: data["SPOTIFY_MODE"].as_str() == Some("api"),
        folder: text("ULTIMA_CARPETA").filter(|p| Path::new(p).is_dir()),
        format: match data["ULTIMO_FORMATO"].as_str() {
            Some("m4a") => Some(AudioFormat::M4a),
            Some("mp3") => Some(AudioFormat::Mp3),
            _ => None,
        },
    }
}

/// Una sola vez, y sin pisar lo que ya se haya elegido en esta versión.
pub async fn import(state: &AppState) -> AppResult<()> {
    let Some(file) = folder().map(|dir| dir.join("config.json")) else {
        return Ok(());
    };
    let Ok(bytes) = std::fs::read(file) else {
        return Ok(());
    };
    let done = state
        .db
        .call(|c| {
            let sql = "SELECT COUNT(*) FROM settings WHERE key = ?1";
            Ok(c.query_row(sql, [MARK], |r| r.get::<_, u32>(0))? > 0)
        })
        .await?;
    if done {
        return Ok(());
    }
    let old = read(&serde_json::from_slice(&bytes)?);
    if state
        .db
        .call(crate::settings::load)
        .await?
        .language
        .is_none()
    {
        let patch = SettingsPatch {
            language: old.language,
            ..SettingsPatch::default()
        };
        state
            .db
            .call(move |c| crate::settings::patch(c, patch))
            .await?;
    }
    if let Some((id, secret)) = &old.keys {
        if !state.spotify.status().await.has_keys {
            // Unas claves antiguas mal escritas no impiden el resto.
            if state.spotify.set_keys(id, secret).await.is_ok() && !old.api_mode {
                state
                    .spotify
                    .set_mode(crate::model::SpotifyMode::Public)
                    .await?;
            }
        }
    }
    if state.downloads.snapshot().options.folder.is_empty() {
        state
            .downloads
            .change(|batch| {
                batch.options.folder = old.folder.unwrap_or_default();
                batch.options.format = old.format.unwrap_or_default();
                Ok(())
            })
            .await?;
    }
    state
        .db
        .call(|c| {
            c.execute(
                "INSERT OR REPLACE INTO settings(key, value) VALUES(?1, 'true')",
                params![MARK],
            )?;
            Ok(())
        })
        .await
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_the_old_names() {
        let old = read(&serde_json::json!({
            "IDIOMA": "itl", "CLIENT_ID": "abc", "CLIENT_SECRET": " ",
            "ULTIMO_FORMATO": "m4a", "ULTIMA_CARPETA": "Z:/no-existe"
        }));
        assert!(old.language == Some(Language::It) && old.format == Some(AudioFormat::M4a));
        assert!(old.keys.is_none() && old.folder.is_none());
    }
}
