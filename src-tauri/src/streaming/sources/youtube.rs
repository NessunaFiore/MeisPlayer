use std::sync::Arc;

use async_trait::async_trait;

use crate::error::AppResult;
use crate::model::Track;
use crate::streaming::matcher::{rank, Candidate};
use crate::streaming::source::AudioSource;
use crate::ytdlp::YtDlp;

pub struct YouTube(pub Arc<YtDlp>);

#[async_trait]
impl AudioSource for YouTube {
    async fn candidates(&self, track: &Track) -> AppResult<Vec<String>> {
        let found = self.0.search(&super::query(track)).await?;
        let list = found
            .into_iter()
            .map(|flat| Candidate {
                id: flat.id,
                title: flat.title,
                duration_ms: flat.duration.map(|s| (s * 1000.0) as u32),
            })
            .collect();
        Ok(rank(&track.title, track.duration_ms, list))
    }
}
