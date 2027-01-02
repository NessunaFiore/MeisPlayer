//! Portadas de internet de las canciones de «Sin conexión», guardadas para los temas personalizados:
//! con ellos puestos no se baja ninguna imagen.

use std::collections::HashSet;
use std::path::{Path, PathBuf};
use std::time::Duration;

use sha1::{Digest, Sha1};

use crate::error::AppResult;

const START_DELAY: Duration = Duration::from_secs(20);
const CHECK_EVERY: Duration = Duration::from_secs(60);
const MAX_BYTES: usize = 5 * 1024 * 1024;

fn name(url: &str) -> String {
    Sha1::digest(url.as_bytes())
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect()
}

pub fn file(dir: &Path, url: &str) -> PathBuf {
    dir.join(name(url))
}

/// Guarda las que faltan y borra las que ya no hacen falta. `dead`: las que el servidor no da.
async fn pass(
    http: &reqwest::Client,
    dir: &Path,
    urls: &HashSet<String>,
    dead: &mut HashSet<String>,
) -> AppResult<()> {
    tokio::fs::create_dir_all(dir).await?;
    let wanted: HashSet<String> = urls.iter().map(|url| name(url)).collect();
    let mut entries = tokio::fs::read_dir(dir).await?;
    while let Some(entry) = entries.next_entry().await? {
        if !wanted.contains(&*entry.file_name().to_string_lossy()) {
            tokio::fs::remove_file(entry.path()).await?;
        }
    }
    for url in urls {
        let target = file(dir, url);
        if dead.contains(url) || target.exists() {
            continue;
        }
        let response = http.get(url).send().await?;
        let good = response.status().is_success();
        let bytes = response.bytes().await?;
        if !good || bytes.is_empty() || bytes.len() > MAX_BYTES {
            dead.insert(url.clone());
            continue;
        }
        // Con otro nombre hasta estar entera.
        let part = target.with_extension("part");
        tokio::fs::write(&part, &bytes).await?;
        tokio::fs::rename(&part, &target).await?;
    }
    Ok(())
}

/// Solo con la vista normal. `songs` da las direcciones de las portadas que se quieren.
pub async fn keep<F, R>(http: reqwest::Client, dir: PathBuf, songs: F)
where
    F: Fn() -> R,
    R: std::future::Future<Output = AppResult<HashSet<String>>>,
{
    let mut dead = HashSet::new();
    tokio::time::sleep(START_DELAY).await;
    loop {
        let result = match songs().await {
            Ok(urls) => pass(&http, &dir, &urls, &mut dead).await,
            Err(error) => Err(error),
        };
        if let Err(error) = result {
            tracing::debug!(code = error.code(), "portadas sin guardar por ahora");
        }
        tokio::time::sleep(CHECK_EVERY).await;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use axum::http::StatusCode;
    use axum::routing::get;

    #[tokio::test]
    async fn saves_what_is_missing_and_forgets_the_rest() {
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
            .await
            .expect("puerto");
        let base = format!("http://{}", listener.local_addr().expect("dirección"));
        let router = axum::Router::new()
            .route("/a", get(|| async { "imagen" }))
            .route("/b", get(|| async { (StatusCode::NOT_FOUND, "no") }));
        tokio::spawn(async move { axum::serve(listener, router).await });
        let dir = std::env::temp_dir().join(format!("meis-web-covers-{}", std::process::id()));
        std::fs::create_dir_all(&dir).expect("carpeta");
        std::fs::write(dir.join("vieja"), "x").expect("vieja");

        let (good, bad) = (format!("{base}/a"), format!("{base}/b"));
        let urls = HashSet::from([good.clone(), bad.clone()]);
        let mut dead = HashSet::new();
        let http = reqwest::Client::new();
        pass(&http, &dir, &urls, &mut dead).await.expect("pasada");
        assert_eq!(
            std::fs::read(file(&dir, &good)).expect("guardada"),
            b"imagen"
        );
        assert!(!file(&dir, &bad).exists() && dead.contains(&bad));
        assert!(!dir.join("vieja").exists());

        pass(&http, &dir, &HashSet::new(), &mut dead)
            .await
            .expect("pasada");
        assert!(!file(&dir, &good).exists());
        std::fs::remove_dir_all(dir).expect("limpiar");
    }
}
