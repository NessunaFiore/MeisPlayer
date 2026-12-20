use std::sync::Arc;

use async_trait::async_trait;

use crate::error::AppResult;
use crate::innertube::Client;
use crate::model::{Track, TrackRef};
use crate::streaming::matcher::{rank, Candidate};
use crate::streaming::source::AudioSource;

pub struct YouTubeMusic(pub Arc<Client>);

#[async_trait]
impl AudioSource for YouTubeMusic {
    async fn candidates(&self, track: &Track) -> AppResult<Vec<String>> {
        let found = self.0.search_songs(&super::query(track)).await?;
        let list = found
            .into_iter()
            .filter_map(|other| match other.source {
                TrackRef::Stream { video_id } => Some(Candidate {
                    id: video_id,
                    title: other.title,
                    duration_ms: other.duration_ms,
                }),
                TrackRef::Local { .. } => None,
            })
            .collect();
        Ok(rank(&track.title, track.duration_ms, list))
    }
}
