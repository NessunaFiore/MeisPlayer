mod youtube;
mod youtube_music;

pub use youtube::YouTube;
pub use youtube_music::YouTubeMusic;

use crate::model::Track;

fn query(track: &Track) -> String {
    format!("{} {}", track.artist_line(), track.title)
        .trim()
        .to_owned()
}
