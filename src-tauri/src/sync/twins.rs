//! A file on this computer and the online song it is: what travels is the song, never the file.

use std::collections::HashMap;

use rusqlite::Connection;

use super::state::{portable, List};
use crate::error::AppResult;
use crate::model::{Song, Track, TrackRef};

/// Seconds two versions of one recording may differ.
const SLACK_MS: u32 = 2_000;

#[derive(Default)]
pub struct Twins {
    /// Online song of each file, by track id.
    online: HashMap<String, String>,
}

fn words(text: &str) -> String {
    text.trim().to_lowercase()
}

/// The same song by its details, as the linked phone would pair it.
fn alike(a: &Track, b: &Track) -> bool {
    let artist = |t: &Track| t.artists.first().map(|a| words(a)).unwrap_or_default();
    let length = match (a.duration_ms, b.duration_ms) {
        (Some(a), Some(b)) => a.abs_diff(b) <= SLACK_MS,
        _ => true,
    };
    words(&a.title) == words(&b.title) && artist(a) == artist(b) && length
}

impl Twins {
    /// Files downloaded with the app, the ones paired with a linked phone and the ones matched before.
    pub fn load(
        db: &Connection,
        before: &std::collections::BTreeMap<String, String>,
    ) -> AppResult<Self> {
        let mut online: HashMap<String, String> = before.clone().into_iter().collect();
        let mut pairs = db.prepare(
            "SELECT DISTINCT pc_track, phone_track FROM link_items
             WHERE pc_track LIKE 'local:%' AND phone_track LIKE 'ytmusic:%'",
        )?;
        for row in pairs.query_map([], |r| Ok((r.get(0)?, r.get(1)?)))? {
            let (file, song) = row?;
            online.insert(file, song);
        }
        let mut saved = db.prepare(
            "SELECT song, path FROM downloads WHERE NOT failed AND path <> '' ORDER BY id",
        )?;
        let rows = saved.query_map([], |r| Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?)))?;
        for row in rows {
            let (song, path) = row?;
            let song: Song = serde_json::from_str(&song).unwrap_or_default();
            if let Some(video) = song.video_id {
                online.insert(format!("local:{path}"), format!("ytmusic:{video}"));
            }
        }
        Ok(Self { online })
    }

    /// Id of the online song, if known.
    pub fn id<'a>(&'a self, track: &'a Track) -> Option<&'a str> {
        match track.source {
            TrackRef::Stream { .. } => Some(&track.id),
            TrackRef::Local { .. } => self.online.get(&track.id).map(String::as_str),
        }
    }

    /// The files among these that are known to be an online song.
    pub fn known(&self, tracks: &[Track]) -> Vec<(String, String)> {
        let files = tracks.iter().filter(|t| portable(t).is_none());
        files
            .filter_map(|t| Some((t.id.clone(), self.online.get(&t.id)?.clone())))
            .collect()
    }

    /// What travels for this song; `None` for a file nobody else could open.
    pub fn travelling(&self, track: &Track) -> Option<Track> {
        if matches!(track.source, TrackRef::Stream { .. }) {
            return portable(track);
        }
        let id = self.online.get(&track.id)?;
        let video = id.strip_prefix("ytmusic:")?;
        let mut song = track.clone();
        song.id.clone_from(id);
        song.source = TrackRef::Stream {
            video_id: video.to_owned(),
        };
        song.cover_url = Some(format!("https://i.ytimg.com/vi/{video}/hqdefault.jpg"));
        song.cover_key = None;
        Some(song)
    }

    /// Pairs files with songs the list already has, so they are not added a second time.
    /// Returns the new pairs.
    pub fn pair(&mut self, tracks: &[Track], list: &List) -> Vec<(String, String)> {
        let here: Vec<String> = tracks
            .iter()
            .filter_map(|t| self.id(t).map(str::to_owned))
            .collect();
        let mut free: Vec<&Track> = list
            .live()
            .into_iter()
            .filter(|t| !here.contains(&t.id))
            .collect();
        let mut found = Vec::new();
        for file in tracks {
            if self.id(file).is_some() {
                continue;
            }
            if let Some(at) = free.iter().position(|song| alike(file, song)) {
                found.push((file.id.clone(), free.remove(at).id.clone()));
            }
        }
        self.online.extend(found.iter().cloned());
        found
    }
}
