//! Invocaciones de yt-dlp. Deno resuelve los retos de JavaScript de YouTube.

use std::path::{Path, PathBuf};
use std::time::Duration;

use serde::Deserialize;
use tokio::process::Command;

use super::errors::classify;
use super::info::Info;
use crate::error::AppResult;

const TIMEOUT: Duration = Duration::from_secs(90);

/// Resultado de una búsqueda plana (sin resolver cada vídeo).
#[derive(Debug, Deserialize)]
pub struct Flat {
    pub id: String,
    #[serde(default)]
    pub title: String,
    pub duration: Option<f64>,
}

#[derive(Deserialize)]
struct FlatList {
    #[serde(default)]
    entries: Vec<Flat>,
}

pub struct YtDlp {
    cache_dir: PathBuf,
}

impl YtDlp {
    pub fn new(cache_dir: PathBuf) -> Self {
        Self { cache_dir }
    }

    fn updated(&self) -> PathBuf {
        self.cache_dir.join("yt-dlp.exe")
    }

    /// El ejecutable propio gana solo si es más reciente que el instalado.
    fn executable(&self) -> AppResult<Command> {
        let bundled = crate::process::sidecar("yt-dlp")?;
        let age = |path: &Path| std::fs::metadata(path).and_then(|m| m.modified()).ok();
        let mut command = crate::process::command("yt-dlp")?;
        let own = self.updated();
        if age(&own).is_some_and(|at| age(&bundled).is_none_or(|b| at > b)) {
            command = crate::process::at(&own);
        }
        Ok(command)
    }

    /// Orden con las opciones comunes a toda invocación.
    pub fn command(&self) -> AppResult<Command> {
        crate::net::check()?;
        let mut command = self.executable()?;
        let deno = crate::process::sidecar("deno")?;
        command
            .args(["--ignore-config", "--no-warnings", "--no-js-runtimes"])
            .arg("--js-runtimes")
            .arg(format!("deno:{}", deno.display()))
            .arg("--cache-dir")
            .arg(self.cache_dir.join("ytdlp"))
            .env("DENO_DIR", self.cache_dir.join("deno"))
            .env("DENO_NO_UPDATE_CHECK", "1");
        Ok(command)
    }

    /// Actualiza una copia en la carpeta de datos; la instalada no se toca.
    pub async fn update(&self) -> AppResult<String> {
        crate::net::check()?;
        let own = self.updated();
        if !own.exists() {
            std::fs::create_dir_all(&self.cache_dir)?;
            std::fs::copy(crate::process::sidecar("yt-dlp")?, &own)?;
        }
        let mut command = crate::process::at(&own);
        command.arg("-U");
        let output = crate::process::run(command, TIMEOUT).await?;
        if !output.status.success() {
            return Err(classify(&String::from_utf8_lossy(&output.stderr)));
        }
        let mut command = crate::process::at(&own);
        command.arg("--version");
        let output = crate::process::run(command, TIMEOUT).await?;
        Ok(String::from_utf8_lossy(&output.stdout).trim().to_owned())
    }

    pub async fn json(
        &self,
        args: &[&str],
        target: &str,
        cookies: Option<&Path>,
    ) -> AppResult<Vec<u8>> {
        self.capture(args, &["--dump-single-json"], target, cookies)
            .await
    }

    /// `output` decide qué se imprime: el JSON completo o solo algunos campos.
    async fn capture(
        &self,
        args: &[&str],
        output: &[&str],
        target: &str,
        cookies: Option<&Path>,
    ) -> AppResult<Vec<u8>> {
        let mut command = self.command()?;
        command
            .args(args)
            .args(
                cookies
                    .map(|path| [Path::new("--cookies"), path])
                    .into_iter()
                    .flatten(),
            )
            .args(output)
            .args(["--", target]);
        let output = crate::process::run(command, TIMEOUT).await?;
        if !output.status.success() {
            return Err(classify(&String::from_utf8_lossy(&output.stderr)));
        }
        Ok(output.stdout)
    }

    /// Mejor audio de un vídeo; se prefiere webm/opus porque busca con precisión.
    ///
    /// Solo se imprimen los tres campos que se usan: la ficha completa pesa cientos de KB.
    /// No se salta la descarga de la página del vídeo: con eso YouTube pide verificar que
    /// no eres un robot en muchas canciones.
    pub async fn info(&self, url: &str, cookies: Option<&Path>) -> AppResult<Info> {
        let args = [
            "--no-playlist",
            "--extractor-args",
            "youtube:skip=hls,translated_subs",
            "-f",
            "bestaudio[ext=webm]/bestaudio[ext=m4a]/bestaudio",
        ];
        let print = ["--print", "%(.{url,ext,http_headers})j"];
        Ok(serde_json::from_slice(
            &self.capture(&args, &print, url, cookies).await?,
        )?)
    }

    pub async fn search(&self, query: &str) -> AppResult<Vec<Flat>> {
        let target = format!("ytsearch5:{query}");
        let bytes = self.json(&["--flat-playlist"], &target, None).await?;
        Ok(serde_json::from_slice::<FlatList>(&bytes)?.entries)
    }
}
