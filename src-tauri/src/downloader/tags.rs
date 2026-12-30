//! Convierte y etiqueta con FFmpeg: datos, portada y letra.

use std::path::Path;
use std::time::Duration;

use crate::error::{AppError, AppResult};
use crate::lyrics::online::Found as Lyrics;
use crate::model::{AudioFormat, Song};

const LIMIT: Duration = Duration::from_secs(600);

pub struct Input<'a> {
    pub audio: &'a Path,
    pub cover: Option<&'a Path>,
    pub song: &'a Song,
    pub lyrics: Option<&'a Lyrics>,
    pub format: AudioFormat,
}

pub async fn write(input: Input<'_>, target: &Path) -> AppResult<()> {
    let mut command = crate::process::command("ffmpeg")?;
    command.args(["-v", "error", "-y", "-i"]).arg(input.audio);
    if let Some(cover) = input.cover {
        command.arg("-i").arg(cover);
    }
    command.args(["-map", "0:a"]);
    if input.cover.is_some() {
        command.args([
            "-map",
            "1:v",
            "-c:v",
            "copy",
            "-disposition:v",
            "attached_pic",
        ]);
    }
    let extension = input
        .audio
        .extension()
        .and_then(|e| e.to_str())
        .unwrap_or_default();
    match (input.format, extension) {
        (AudioFormat::Mp3, "mp3") | (AudioFormat::M4a, "m4a") => command.args(["-c:a", "copy"]),
        (AudioFormat::Mp3, _) => command.args(["-c:a", "libmp3lame", "-b:a", "192k"]),
        (AudioFormat::M4a, _) => command.args(["-c:a", "aac", "-b:a", "192k"]),
    };
    let song = input.song;
    let artist = clean_artist(&song.artist);
    let tags = [
        ("title", song.title.as_str()),
        ("artist", artist.as_str()),
        ("album", song.album.as_str()),
        ("date", song.year.as_str()),
    ];
    for (key, value) in tags {
        if !value.is_empty() {
            command.arg("-metadata").arg(format!("{key}={value}"));
        }
    }
    match input.format {
        AudioFormat::Mp3 => command.args(["-id3v2_version", "3", "-f", "mp3"]),
        AudioFormat::M4a => {
            if let Some(lyrics) = input.lyrics {
                command
                    .arg("-metadata")
                    .arg(format!("lyrics={}", lyrics.plain));
            }
            command.args(["-f", "ipod"])
        }
    };
    command.arg(target);
    let output = crate::process::run(command, LIMIT).await?;
    if !output.status.success() {
        return Err(AppError::Ffmpeg("no se pudo etiquetar".to_owned()));
    }
    // FFmpeg no escribe USLT ni SYLT en MP3.
    if let (AudioFormat::Mp3, Some(lyrics)) = (input.format, input.lyrics) {
        if let Some(tagged) = super::id3::add_lyrics(&std::fs::read(target)?, lyrics) {
            std::fs::write(target, tagged)?;
        }
    }
    Ok(())
}

const TOPIC_SUFFIXES: &[&str] = &[
    " - topic",
    " - tema",
    " - argomento",
    " - thema",
    " - thème",
    " - theme",
    " - トピック",
    " - 주제",
    " - тема",
    " - 主题",
    " - 主題",
];

/// Quita el sufijo de canal temático autogenerado por YouTube (`- Tema`, `- Topic`, etc.).
pub fn clean_artist(raw: &str) -> String {
    let trimmed = raw.trim();
    let lower = trimmed.to_lowercase();
    for suffix in TOPIC_SUFFIXES {
        if lower.ends_with(suffix) {
            let cut = trimmed.len().saturating_sub(suffix.len());
            if let Some(head) = trimmed.get(..cut) {
                return head.trim_end().to_owned();
            }
        }
    }
    trimmed.to_owned()
}

#[cfg(test)]
mod tests {
    use super::clean_artist;

    #[test]
    fn strips_youtube_topic_suffixes() {
        assert_eq!(
            clean_artist("Karen y Los Remedios - Tema"),
            "Karen y Los Remedios"
        );
        assert_eq!(clean_artist("Radiohead - Topic"), "Radiohead");
        assert_eq!(clean_artist("Måneskin - Argomento"), "Måneskin");
        assert_eq!(clean_artist("YOASOBI - トピック"), "YOASOBI");
        assert_eq!(clean_artist("Ramona"), "Ramona");
    }
}
