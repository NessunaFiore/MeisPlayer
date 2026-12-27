//! Lee un vídeo o una lista de YouTube: YouTube Music responde al momento; yt-dlp, que
//! tarda unos diez segundos en arrancar, queda para lo que allí no esté.

use std::path::Path;
use std::time::Duration;

use serde::Deserialize;

use crate::error::{AppError, AppResult};
use crate::innertube::Client;
use crate::model::{Entry, ListRef, Origin, Song, Track, TrackRef};
use crate::ytdlp::YtDlp;

use super::matching::larger;

/// Pasado este tiempo se prueba con yt-dlp.
const QUICK_LIMIT: Duration = Duration::from_secs(12);
/// YouTube Music se lee hasta unas mil canciones: una lista así puede estar cortada.
const QUICK_SONGS: usize = 1000;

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

fn list_id(url: &str) -> Option<&str> {
    let rest = url.split_once("list=")?.1;
    let end = rest.find(['&', '#']).unwrap_or(rest.len());
    Some(&rest[..end]).filter(|id| !id.is_empty())
}

fn from_track(track: Track) -> Option<Song> {
    let TrackRef::Stream { video_id: id } = track.source else {
        return None;
    };
    Some(Song {
        title: track.title,
        artist: track.artists.join(", "),
        album: track.album.unwrap_or_default(),
        duration_ms: track.duration_ms.unwrap_or(0),
        cover_url: track
            .cover_url
            .map(|url| larger(&url))
            .or_else(|| Some(format!("https://i.ytimg.com/vi/{id}/hqdefault.jpg"))),
        link: format!("https://www.youtube.com/watch?v={id}"),
        video_id: Some(id),
        origin: Origin::Youtube,
        ..Song::default()
    })
}

async fn from_music(client: &Client, url: &str) -> AppResult<(Vec<Song>, Option<ListRef>)> {
    if !is_playlist(url) {
        let id = video_id(url).ok_or(AppError::InvalidInput("enlace de YouTube"))?;
        let song = from_track(client.video(id).await?);
        return Ok((song.into_iter().collect(), None));
    }
    let id = format!("VL{}", list_id(url).ok_or(AppError::NotFound)?);
    let page = client.collection(&id, None).await?;
    let songs: Vec<Song> = page
        .sections
        .into_iter()
        .take(1)
        .flat_map(|section| section.items)
        .filter_map(|entry| match entry {
            Entry::Track { track } => from_track(track),
            Entry::Collection { .. } => None,
        })
        .collect();
    if songs.len() >= QUICK_SONGS {
        return Err(AppError::NotFound);
    }
    Ok((songs, page.title.map(|name| ListRef { id, name })))
}

/// `None` si YouTube Music no lo tiene o tarda demasiado.
pub async fn quick(client: &Client, url: &str) -> Option<(Vec<Song>, Option<ListRef>)> {
    match tokio::time::timeout(QUICK_LIMIT, from_music(client, url)).await {
        Ok(Ok(found)) => Some(found).filter(|(songs, _)| !songs.is_empty()),
        Ok(Err(error)) => {
            tracing::warn!(code = error.code(), "el enlace se leerá con yt-dlp");
            None
        }
        Err(_) => None,
    }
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
    use std::sync::Arc;

    use super::*;
    use crate::events::EventSink;
    use crate::session::SessionManager;

    struct Silent;
    impl EventSink for Silent {
        fn emit(&self, _: &str, _: serde_json::Value) {}
    }

    #[test]
    fn tells_videos_playlists_and_radios_apart() {
        assert_eq!(
            video_id("https://youtu.be/dQw4w9WgXcQ?t=1"),
            Some("dQw4w9WgXcQ")
        );
        assert!(is_youtube("https://music.youtube.com/watch?v=x"));
        assert!(!is_youtube("https://youtube.com.evil.test/x"));
        assert!(is_playlist("https://youtube.com/playlist?list=PL1"));
        assert_eq!(
            list_id("https://youtube.com/playlist?list=PL1&si=x"),
            Some("PL1")
        );
        assert_eq!(list_id("https://youtube.com/playlist?list="), None);
        assert!(!is_playlist("https://youtube.com/watch?v=a&list=RDa"));
    }

    /// Con red: `cargo test quick_live -- --ignored --nocapture`
    #[tokio::test]
    #[ignore = "usa la red"]
    async fn quick_live() {
        let folder = std::env::temp_dir().join(format!("meis-links-{}", std::process::id()));
        let data = crate::paths::DataDir::at(folder.clone()).expect("data");
        let session = Arc::new(SessionManager::open(&data, Arc::new(Silent)));
        let client = Client::new(reqwest::Client::new(), session, "es");
        for url in [
            "https://www.youtube.com/watch?v=jNQXAC9IVRw",
            "https://youtu.be/kJQP7kiw5Fk?si=x",
            "https://www.youtube.com/playlist?list=PLFgquLnL59alCl_2TQvOiD5Vgm1hCaGSI",
        ] {
            let start = std::time::Instant::now();
            let (songs, list) = quick(&client, url).await.expect("enlace");
            let first = &songs[0];
            println!(
                "{} ms, {} canciones, {:?}: {} - {} {} ms {:?}",
                start.elapsed().as_millis(),
                songs.len(),
                list.map(|l| l.name),
                first.artist,
                first.title,
                first.duration_ms,
                first.cover_url
            );
        }
        let _ = std::fs::remove_dir_all(folder);
    }
}
