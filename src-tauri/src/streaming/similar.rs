//! Canciones parecidas a una dada, según la radio de YouTube Music.

use std::sync::Arc;

use super::source::AudioSource;
use super::sources::YouTubeMusic;
use crate::error::{AppError, AppResult};
use crate::innertube::Client;
use crate::model::{Track, TrackRef};

pub struct Similar {
    client: Arc<Client>,
    music: YouTubeMusic,
}

impl Similar {
    pub fn new(client: Arc<Client>) -> Self {
        Self {
            music: YouTubeMusic(client.clone()),
            client,
        }
    }

    /// Una pista local se busca antes en YouTube Music para poder partir de ella.
    pub async fn to(&self, track: &Track) -> AppResult<Vec<Track>> {
        let video = match &track.source {
            TrackRef::Stream { video_id } => video_id.clone(),
            TrackRef::Local { .. } => self
                .music
                .candidates(track)
                .await?
                .into_iter()
                .next()
                .ok_or(AppError::NotFound)?,
        };
        self.client.radio(&format!("RDAMVM{video}")).await
    }
}
