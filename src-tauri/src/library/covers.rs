//! Miniaturas de portada, compartidas por álbum y con la clave de la versión 5.

use std::path::{Path, PathBuf};
use std::time::Duration;

use sha1::{Digest, Sha1};

use crate::error::AppResult;

const SIZE: u32 = 320;
const FOLDER_IMAGES: [&str; 4] = ["cover.jpg", "folder.jpg", "front.jpg", "cover.png"];

/// Misma clave que v5: álbum y artista del álbum, sin distinguir mayúsculas.
pub fn key(album: &str, artist: &str) -> String {
    let raw = format!(
        "{}|{}",
        album.trim().to_lowercase(),
        artist.trim().to_lowercase()
    );
    Sha1::digest(raw.as_bytes())
        .iter()
        .take(8)
        .map(|byte| format!("{byte:02x}"))
        .collect()
}

pub fn file(dir: &Path, key: &str) -> PathBuf {
    dir.join(format!("{key}.jpg"))
}

/// Dirección estable que sirve el protocolo `cover` de la aplicación.
pub fn url(dir: &Path, key: &str) -> Option<String> {
    (!key.is_empty() && file(dir, key).exists()).then(|| format!("http://cover.localhost/{key}"))
}

/// Recorta la imagen a un cuadrado centrado y la reduce.
pub async fn square(source: &Path, target: &Path, size: u32) -> AppResult<bool> {
    resize(source, target, &size.to_string()).await
}

/// Como `square`, sin ampliar una imagen más pequeña que `limit`.
pub async fn square_at_most(source: &Path, target: &Path, limit: u32) -> AppResult<bool> {
    resize(source, target, &format!("'min(iw,{limit})'")).await
}

async fn resize(source: &Path, target: &Path, side: &str) -> AppResult<bool> {
    let filter = format!("crop='min(iw,ih)':'min(iw,ih)',scale={side}:-1:flags=lanczos");
    let mut command = crate::process::command("ffmpeg")?;
    command
        .args(["-v", "error", "-y", "-i"])
        .arg(source)
        .args(["-an", "-frames:v", "1", "-q:v", "2", "-vf", &filter])
        .arg(target);
    let output = crate::process::run(command, Duration::from_secs(20)).await?;
    Ok(output.status.success() && target.exists())
}

/// Señal de que este álbum ya se miró y no tiene imagen.
fn missing(dir: &Path, key: &str) -> PathBuf {
    dir.join(format!("{key}.none"))
}

/// El archivo cambió: se vuelve a buscar su portada.
pub fn forget(dir: &Path, key: &str) {
    let _ = std::fs::remove_file(missing(dir, key));
}

/// Ya hay miniatura, o se sabe que no existe.
pub fn settled(dir: &Path, key: &str) -> bool {
    file(dir, key).exists() || missing(dir, key).exists()
}

/// Portada incrustada en el audio o, si no la hay, imagen junto al archivo.
pub async fn ensure(dir: &Path, key: &str, audio: &Path) -> AppResult<()> {
    let target = file(dir, key);
    if settled(dir, key) || square(audio, &target, SIZE).await? {
        return Ok(());
    }
    let image = audio.parent().and_then(|folder| {
        FOLDER_IMAGES
            .iter()
            .map(|name| folder.join(name))
            .find(|path| path.exists())
    });
    if let Some(image) = image {
        if square(&image, &target, SIZE).await? {
            return Ok(());
        }
    }
    std::fs::write(missing(dir, key), [])?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn matches_the_v5_key() {
        // sha1("álbum|ana")[:16], calculado con la función de v5.
        assert_eq!(key(" Álbum ", "ANA"), key("álbum", "ana"));
        assert_eq!(key("", "").len(), 16);
        assert_eq!(key("", ""), "3eb416223e9e69e6");
    }
}
