//! Actualización desde la última publicación de GitHub: basta con subir el instalador.

use std::path::{Path, PathBuf};

use futures_util::StreamExt;
use serde::Deserialize;
use sha1::Digest as _;
use sha2::Sha256;
use tokio::io::{AsyncReadExt, AsyncWriteExt};

use crate::error::{AppError, AppResult};

const LATEST: &str = "https://api.github.com/repos/NessunaFiore/MeisPlayer/releases/latest";
/// Solo se ejecuta lo que venga de las publicaciones de este repositorio.
const DOWNLOADS: &str = "https://github.com/NessunaFiore/MeisPlayer/releases/download/";

#[derive(Deserialize)]
struct Release {
    tag_name: String,
    #[serde(default)]
    assets: Vec<Asset>,
}

#[derive(Deserialize)]
struct Asset {
    name: String,
    browser_download_url: String,
    size: u64,
    /// `sha256:…`, lo calcula GitHub al subir el archivo.
    digest: Option<String>,
}

pub struct Installer {
    pub version: String,
    url: String,
    size: u64,
    digest: Option<String>,
}

fn failed(error: impl std::fmt::Display) -> AppError {
    tracing::warn!(%error, "actualización");
    AppError::Internal("no se pudo actualizar".to_owned())
}

/// `V6.1` o `v6.1.0` -> `[6, 1, 0]`.
fn parts(version: &str) -> Option<[u64; 3]> {
    let mut found = [0; 3];
    let clean = version.trim().trim_start_matches(['v', 'V']).trim();
    for (index, part) in clean.split('.').enumerate() {
        *found.get_mut(index)? = part.parse().ok()?;
    }
    Some(found)
}

/// El instalador publicado, solo si es más nuevo que `current`.
fn pick(release: Release, current: &str) -> Option<Installer> {
    if parts(&release.tag_name)? <= parts(current)? {
        return None;
    }
    let asset = release.assets.into_iter().find(|a| {
        let name = a.name.to_ascii_lowercase();
        name.ends_with(".exe")
            && name.contains("setup")
            && a.browser_download_url.starts_with(DOWNLOADS)
    })?;
    Some(Installer {
        version: release.tag_name.trim_start_matches(['v', 'V']).to_owned(),
        url: asset.browser_download_url,
        size: asset.size,
        digest: asset.digest,
    })
}

pub async fn newer(http: &reqwest::Client) -> AppResult<Option<Installer>> {
    // Lo publicado es la versión normal: la beta no debe instalarla encima.
    if crate::channel::BETA {
        return Ok(None);
    }
    let response = http
        .get(LATEST)
        .header("User-Agent", "MeisPlayer")
        .header("Accept", "application/vnd.github+json")
        .send()
        .await
        .map_err(failed)?;
    // Sin publicaciones todavía.
    if response.status() == reqwest::StatusCode::NOT_FOUND {
        return Ok(None);
    }
    let release = response
        .error_for_status()
        .map_err(failed)?
        .json()
        .await
        .map_err(failed)?;
    Ok(pick(release, env!("CARGO_PKG_VERSION")))
}

/// La descarga automática y el botón pueden coincidir: una espera a la otra.
static ONE_AT_A_TIME: tokio::sync::Mutex<()> = tokio::sync::Mutex::const_new(());

fn hex(hash: Sha256) -> String {
    hash.finalize().iter().map(|b| format!("{b:02x}")).collect()
}

/// Si ya se descargó antes y sigue intacto. Sin huella publicada no se puede saber.
async fn intact(path: &Path, installer: &Installer) -> bool {
    let Some(expected) = &installer.digest else {
        return false;
    };
    let Ok(mut file) = tokio::fs::File::open(path).await else {
        return false;
    };
    let mut hash = Sha256::new();
    let mut buffer = vec![0; 1 << 16];
    loop {
        match file.read(&mut buffer).await {
            Ok(0) => return *expected == format!("sha256:{}", hex(hash)),
            Ok(n) => hash.update(&buffer[..n]),
            Err(_) => return false,
        }
    }
}

/// Descarga a la carpeta temporal y comprueba que llegó entero. Si ya estaba, no la repite.
pub async fn download(
    http: &reqwest::Client,
    installer: &Installer,
    progress: impl Fn(u64),
) -> AppResult<PathBuf> {
    let path = std::env::temp_dir().join(format!("MeisPlayer-{}-setup.exe", installer.version));
    let _turn = ONE_AT_A_TIME.lock().await;
    if intact(&path, installer).await {
        progress(100);
        return Ok(path);
    }
    let response = http
        .get(&installer.url)
        .header("User-Agent", "MeisPlayer")
        .send()
        .await
        .and_then(reqwest::Response::error_for_status)
        .map_err(failed)?;
    let mut file = tokio::fs::File::create(&path).await.map_err(failed)?;
    let mut hash = Sha256::new();
    let mut done = 0;
    let mut stream = response.bytes_stream();
    while let Some(chunk) = stream.next().await {
        let chunk = chunk.map_err(failed)?;
        hash.update(&chunk);
        file.write_all(&chunk).await.map_err(failed)?;
        done += chunk.len() as u64;
        progress(done * 100 / installer.size.max(1));
    }
    file.flush().await.map_err(failed)?;
    drop(file);
    let hex = hex(hash);
    let damaged = installer
        .digest
        .as_ref()
        .is_some_and(|d| *d != format!("sha256:{hex}"));
    if done != installer.size || damaged {
        let _ = tokio::fs::remove_file(&path).await;
        return Err(failed("la descarga llegó dañada"));
    }
    Ok(path)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn release(tag: &str, url: &str) -> Release {
        Release {
            tag_name: tag.to_owned(),
            assets: vec![Asset {
                name: "MeisPlayer-6.1.0-setup.exe".to_owned(),
                browser_download_url: url.to_owned(),
                size: 1,
                digest: None,
            }],
        }
    }

    #[test]
    fn solo_ofrece_versiones_mas_nuevas() {
        let url = format!("{DOWNLOADS}V6.1/MeisPlayer-6.1.0-setup.exe");
        let found = pick(release("V6.1", &url), "6.0.0");
        assert_eq!(found.map(|i| i.version), Some("6.1".to_owned()));
        assert!(pick(release("V6.0", &url), "6.0.0").is_none());
        assert!(pick(release("v5.0", &url), "6.0.0").is_none());
        assert!(pick(release("beta", &url), "6.0.0").is_none());
    }

    #[tokio::test]
    async fn no_repite_una_descarga_intacta() {
        let path = std::env::temp_dir().join(format!("meis-update-{}.exe", std::process::id()));
        std::fs::write(&path, b"hola").expect("archivo");
        let mut hash = Sha256::new();
        hash.update(b"hola");
        let mut installer = Installer {
            version: "9.0".to_owned(),
            url: String::new(),
            size: 4,
            digest: Some(format!("sha256:{}", hex(hash))),
        };
        assert!(intact(&path, &installer).await);
        std::fs::write(&path, b"holo").expect("archivo");
        assert!(!intact(&path, &installer).await);
        installer.digest = None;
        assert!(!intact(&path, &installer).await);
        std::fs::remove_file(path).expect("limpiar");
    }

    #[test]
    fn no_descarga_de_otros_sitios() {
        assert!(pick(release("V6.1", "https://example.com/a-setup.exe"), "6.0.0").is_none());
    }
}
