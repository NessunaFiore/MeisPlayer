//! De la cola a mensajes y al revés: cada dispositivo busca la canción a su manera.

use std::collections::HashMap;
use std::path::PathBuf;
use std::sync::Arc;

use futures_util::StreamExt;

use super::protocol::LinkTrack;
use crate::db::Db;
use crate::error::AppResult;
use crate::innertube::Client;
use crate::model::{Track, TrackRef};
use crate::streaming::{rank, Candidate};

pub fn outgoing(track: &Track) -> LinkTrack {
    LinkTrack {
        title: track.title.clone(),
        artists: track.artists.clone(),
        album: track.album.clone(),
        duration_ms: track.duration_ms,
        // Las carátulas del equipo no se pueden abrir desde fuera.
        cover_url: track
            .cover_url
            .clone()
            .filter(|u| u.starts_with("https://")),
        video_id: match &track.source {
            TrackRef::Stream { video_id } => Some(video_id.clone()),
            TrackRef::Local { .. } => None,
        },
    }
}

fn direct(track: &LinkTrack) -> Option<Track> {
    let video_id = track.video_id.clone().filter(|v| {
        v.len() == 11
            && v.bytes()
                .all(|b| b.is_ascii_alphanumeric() || b"-_".contains(&b))
    })?;
    Some(Track {
        id: format!("ytmusic:{video_id}"),
        source: TrackRef::Stream { video_id },
        title: track.title.clone(),
        artists: track.artists.clone(),
        album: track.album.clone(),
        duration_ms: track.duration_ms,
        cover_url: track
            .cover_url
            .clone()
            .filter(|u| u.starts_with("https://")),
        cover_key: None,
    })
}

fn signature(title: &str, artist: Option<&String>) -> (String, String) {
    let artist = artist.map(|a| a.to_lowercase()).unwrap_or_default();
    (title.trim().to_lowercase(), artist.trim().to_owned())
}

pub struct Finder {
    pub db: Db,
    pub covers: PathBuf,
    pub client: Arc<Client>,
}

impl Finder {
    /// Primero la biblioteca y después YouTube Music. Las que no aparecen se omiten.
    pub async fn resolve(&self, tracks: Vec<LinkTrack>) -> AppResult<Vec<Track>> {
        let found = self.resolve_each(tracks).await?;
        Ok(found.into_iter().filter_map(|t| t.ok().flatten()).collect())
    }

    /// Una respuesta por canción. `None`: no existe; un error: no se pudo buscar.
    pub async fn resolve_each(
        &self,
        tracks: Vec<LinkTrack>,
    ) -> AppResult<Vec<AppResult<Option<Track>>>> {
        let covers = self.covers.clone();
        let mut library = HashMap::new();
        if tracks.iter().any(|t| t.video_id.is_none()) {
            for entry in self.db.call(crate::library::repo::all).await? {
                let track = entry.track(&covers);
                library.insert(signature(&track.title, track.artists.first()), track);
            }
        }
        let library = &library;
        Ok(futures_util::stream::iter(tracks)
            .map(|wanted| async move {
                if let Some(track) = direct(&wanted) {
                    return Ok(Some(track));
                }
                match library.get(&signature(&wanted.title, wanted.artists.first())) {
                    Some(track) => Ok(Some(track.clone())),
                    None => self.search(&wanted).await,
                }
            })
            .buffered(4)
            .collect()
            .await)
    }

    async fn search(&self, wanted: &LinkTrack) -> AppResult<Option<Track>> {
        let query = format!("{} {}", wanted.artists.join(" "), wanted.title);
        let found = self.client.search_songs(query.trim()).await?;
        let candidates = found
            .iter()
            .map(|t| Candidate {
                id: t.id.clone(),
                title: t.title.clone(),
                duration_ms: t.duration_ms,
            })
            .collect();
        let best = rank(&wanted.title, wanted.duration_ms, candidates);
        Ok(best
            .first()
            .and_then(|best| found.into_iter().find(|t| &t.id == best)))
    }
}
