//! Lee un vídeo o una lista de YouTube.

use std::path::Path;

use serde::Deserialize;

use crate::error::{AppError, AppResult};
use crate::model::{ListRef, Origin, Song};
use crate::ytdlp::YtDlp;

#[derive(Deserialize, Default)]
struct Video {
    id: Option<String>,
    title: Option<String>,
    uploader: Option<String>,
    channel: Option<String>,
    duration: Option<f64>,
    upload_date: Option<String>,
    thumbnail: Option<String>,
    entries: Option<Vec<Option<Video>>>,
}

pub fn video_id(input: &str) -> Option<&str> {
    let after = ["v=", "youtu.be/", "/shorts/"]
        .iter()
        .find_map(|mark| input.split_once(mark).map(|(_, rest)| rest))?;
    let id = after.get(..11)?;
    id.chars()
        .all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_')
        .then_some(id)
}

pub fn is_youtube(input: &str) -> bool {
    let rest = input.strip_prefix("https://").unwrap_or(input);
    let host = rest.split('/').next().unwrap_or_default();
    [
        "youtube.com",
        "www.youtube.com",
        "music.youtube.com",
        "m.youtube.com",
        "youtu.be",
    ]
    .contains(&host)
}

/// Una "radio" es infinita: solo se toma el vídeo señalado, como en v5.
fn is_playlist(url: &str) -> bool {
    url.contains("list=") && !url.contains("list=RD") && !url.contains("start_radio=1")
}

fn song(video: Video) -> Option<Song> {
    let id = video.id?;
    let artist = video.uploader.or(video.channel).unwrap_or_default();
    Some(Song {
        title: video.title?,
        artist: artist.trim_end_matches(" - Topic").to_owned(),
        year: video
            .upload_date
            .map(|d| d.chars().take(4).collect())
            .unwrap_or_default(),
        duration_ms: (video.duration.unwrap_or(0.0) * 1000.0) as u32,
        cover_url: video
            .thumbnail
            .or_else(|| Some(format!("https://i.ytimg.com/vi/{id}/hqdefault.jpg"))),
        link: format!("https://www.youtube.com/watch?v={id}"),
        video_id: Some(id),
        origin: Origin::Youtube,
        ..Song::default()
    })
}

/// Las canciones del enlace y, si es una lista, cuál.
pub async fn youtube(
    ytdlp: &YtDlp,
    url: &str,
    cookies: Option<&Path>,
) -> AppResult<(Vec<Song>, Option<ListRef>)> {
    let mut named = None;
    let songs: Vec<Song> = if is_playlist(url) {
        let args = ["--flat-playlist", "--ignore-errors"];
        let list: Video = serde_json::from_slice(&ytdlp.json(&args, url, cookies).await?)?;
        // El mismo id con el que YouTube Music abre la lista.
        named = list.id.zip(list.title).map(|(id, name)| ListRef {
            id: format!("VL{id}"),
            name,
        });
        list.entries
            .unwrap_or_default()
            .into_iter()
            .flatten()
            .filter_map(song)
            .collect()
    } else {
        let id = video_id(url).ok_or(AppError::InvalidInput("enlace de YouTube"))?;
        let clean = format!("https://www.youtube.com/watch?v={id}");
        let bytes = ytdlp.json(&["--no-playlist"], &clean, cookies).await?;
        song(serde_json::from_slice(&bytes)?).into_iter().collect()
    };
    if songs.is_empty() {
        return Err(AppError::SourceUnavailable);
    }
    Ok((songs, named))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tells_videos_playlists_and_radios_apart() {
        assert_eq!(
            video_id("https://youtu.be/dQw4w9WgXcQ?t=1"),
            Some("dQw4w9WgXcQ")
        );
        assert!(is_youtube("https://music.youtube.com/watch?v=x"));
        assert!(!is_youtube("https://youtube.com.evil.test/x"));
        assert!(is_playlist("https://youtube.com/playlist?list=PL1"));
        assert!(!is_playlist("https://youtube.com/watch?v=a&list=RDa"));
    }
}
