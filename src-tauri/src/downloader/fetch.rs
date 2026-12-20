//! Descarga el audio con yt-dlp informando del avance.

use std::path::{Path, PathBuf};
use std::time::Duration;

use crate::error::{AppError, AppResult};
use crate::model::AudioFormat;
use crate::ytdlp::YtDlp;

const LIMIT: Duration = Duration::from_secs(900);
const MARK: &str = "meis-percent ";

fn percent(line: &str) -> Option<u8> {
    let value = line.strip_prefix(MARK)?.trim().trim_end_matches('%');
    Some(value.parse::<f32>().ok()?.clamp(0.0, 100.0) as u8)
}

/// `target` es una dirección de YouTube o una búsqueda `ytsearch1:`.
pub async fn audio(
    ytdlp: &YtDlp,
    target: &str,
    format: AudioFormat,
    dir: &Path,
    cookies: Option<&Path>,
    mut progress: impl FnMut(u8),
) -> AppResult<PathBuf> {
    // Para M4A se prefiere AAC: así no hay que recodificar.
    let preference = match format {
        AudioFormat::M4a => "bestaudio[ext=m4a]/bestaudio/best",
        AudioFormat::Mp3 => "bestaudio/best",
    };
    let template = format!("download:{MARK}%(progress._percent_str)s");
    let mut command = ytdlp.command()?;
    command
        .args(["--no-playlist", "--retries", "3", "--fragment-retries", "3"])
        .args(["-f", preference, "--newline", "--progress"])
        .args(["--progress-template", &template])
        .arg("-o")
        .arg(dir.join("source.%(ext)s"));
    if let Some(cookies) = cookies {
        command.arg("--cookies").arg(cookies);
    }
    command.args(["--", target]);
    let (success, errors) = crate::process::stream(command, LIMIT, |line| {
        if let Some(value) = percent(line) {
            progress(value);
        }
    })
    .await?;
    if !success {
        return Err(crate::ytdlp::classify(&errors));
    }
    std::fs::read_dir(dir)?
        .filter_map(Result::ok)
        .map(|entry| entry.path())
        .find(|path| {
            path.file_stem().is_some_and(|s| s == "source")
                && path.extension().is_some_and(|e| e != "part")
        })
        .ok_or(AppError::SourceUnavailable)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_only_marked_progress() {
        assert_eq!(percent("meis-percent  42.7%"), Some(42));
        assert_eq!(percent("[download] 42%"), None);
    }
}
