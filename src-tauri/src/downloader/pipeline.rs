//! Una canción de principio a fin: coincidencia, descarga, portada, letra y etiquetas.

use std::path::{Path, PathBuf};
use std::sync::Arc;

use super::{artwork, fetch, matching, naming, tags};
use crate::error::AppResult;
use crate::innertube::Client;
use crate::lyrics::{lrc, online};
use crate::model::{DownloadOptions, JobStatus, Origin, Song};
use crate::session::SessionManager;
use crate::ytdlp::YtDlp;

pub struct Tools {
    pub ytdlp: Arc<YtDlp>,
    pub innertube: Arc<Client>,
    pub session: Arc<SessionManager>,
    pub http: reqwest::Client,
    /// Carpeta de trabajo, fuera de la del usuario.
    pub scratch: PathBuf,
}

pub struct Outcome {
    pub status: JobStatus,
    pub path: PathBuf,
}

/// Un archivo con ese nombre del mismo artista ya es esta canción.
/// `Ok` es el existente; `Err`, dónde guardar la nueva.
async fn existing(folder: &Path, song: &Song, extension: &str) -> Result<PathBuf, PathBuf> {
    let [plain, qualified] = naming::candidates(folder, &song.title, &song.artist, extension);
    let present = |path: &Path| std::fs::metadata(path).is_ok_and(|m| m.len() > 1024);
    if !present(&plain) {
        return Err(plain);
    }
    let same = crate::ffmpeg::probe(&plain).await.is_ok_and(|probe| {
        let found = probe.artist.unwrap_or_default().to_lowercase();
        found.contains(&song.artist.to_lowercase())
    });
    match (same, present(&qualified)) {
        (true, _) => Ok(plain),
        (false, true) => Ok(qualified),
        (false, false) => Err(qualified),
    }
}

/// Lleva el archivo terminado a su sitio de una sola vez.
fn publish(built: &Path, target: &Path) -> AppResult<()> {
    if std::fs::rename(built, target).is_err() {
        // Otra unidad de disco: copiar a un parcial y renombrar.
        let part = target.with_extension("part");
        std::fs::copy(built, &part)?;
        std::fs::rename(&part, target)?;
    }
    Ok(())
}

impl Tools {
    /// Como v5: una canción que ya estaba sin letra la recibe. Sin portada no se
    /// toca el archivo, para no perder la que tenga.
    async fn add_missing_lyrics(
        &self,
        song: &mut Song,
        options: &DownloadOptions,
        path: &Path,
        work: &Path,
    ) -> AppResult<()> {
        let lrc = path.with_extension("lrc");
        if lrc.exists() {
            return Ok(());
        }
        let found = online::find(&self.http, &song.artist, &song.title, song.duration_ms).await;
        let Some(words) = found.filter(|w| !w.timed.is_empty()) else {
            return Ok(());
        };
        let Some(cover) = self.cover(song, work).await else {
            return Ok(());
        };
        let built = work.join(format!("done.{}", options.format.extension()));
        let input = tags::Input {
            audio: path,
            cover: Some(&cover),
            song,
            lyrics: Some(&words),
            format: options.format,
        };
        tags::write(input, &built).await?;
        publish(&built, path)?;
        std::fs::write(lrc, lrc::to_lrc(&words.timed))?;
        Ok(())
    }

    async fn cover(&self, song: &mut Song, work: &Path) -> Option<PathBuf> {
        if song.cover_url.is_none() && song.origin == Origin::Spotify {
            song.cover_url = crate::spotify::cover(&self.http, &song.link).await;
        }
        artwork::fetch(&self.http, song.cover_url.as_deref()?, work).await
    }

    pub async fn download(
        &self,
        song: &mut Song,
        options: &DownloadOptions,
        work: &Path,
        progress: impl FnMut(u8),
        converting: impl FnOnce(),
    ) -> AppResult<Outcome> {
        if song.origin != Origin::Search {
            matching::complete(&self.innertube, song).await;
        }
        let folder = PathBuf::from(&options.folder);
        std::fs::create_dir_all(&folder)?;
        let extension = options.format.extension();
        let target = match existing(&folder, song, extension).await {
            Ok(path) => {
                if options.lyrics {
                    if let Err(error) = self.add_missing_lyrics(song, options, &path, work).await {
                        tracing::warn!(code = error.code(), "no se pudo completar la letra");
                    }
                }
                return Ok(Outcome {
                    status: JobStatus::Skipped,
                    path,
                });
            }
            Err(target) => target,
        };
        let cookies = self.session.cookie_file()?;
        let source = match &song.video_id {
            Some(id) => format!("https://music.youtube.com/watch?v={id}"),
            None => format!("ytsearch1:{} {}", song.artist, song.title),
        };
        let jar = cookies.as_ref().map(|c| c.path());
        let audio = fetch::audio(&self.ytdlp, &source, options.format, work, jar, progress).await?;
        converting();
        let cover = self.cover(song, work).await;
        let words = if options.lyrics {
            online::find(&self.http, &song.artist, &song.title, song.duration_ms).await
        } else {
            None
        };
        // Se arma fuera de la carpeta final: un cierre a mitad no deja archivos rotos.
        let built = work.join(format!("done.{extension}"));
        let input = tags::Input {
            audio: &audio,
            cover: cover.as_deref(),
            song,
            lyrics: words.as_ref(),
            format: options.format,
        };
        tags::write(input, &built).await?;
        publish(&built, &target)?;
        if let Some(words) = words.filter(|w| !w.timed.is_empty()) {
            std::fs::write(target.with_extension("lrc"), lrc::to_lrc(&words.timed))?;
        }
        Ok(Outcome {
            status: JobStatus::Done,
            path: target,
        })
    }
}
