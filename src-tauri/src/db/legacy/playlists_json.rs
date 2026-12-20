//! `playlists.json`: Favoritos y las listas del usuario, con sus canciones.

use std::path::Path;

use rusqlite::{Connection, OptionalExtension};
use serde::Deserialize;

use crate::error::{AppError, AppResult};
use crate::library::{covers, playlists, repo};
use crate::model::{Track, TrackRef};

#[derive(Deserialize, Default)]
#[serde(default)]
struct List {
    name: String,
    system_kind: String,
    ytmusic_playlist_id: String,
    cover_path: String,
    tracks: Vec<Song>,
}

#[derive(Deserialize, Default)]
#[serde(default)]
struct Song {
    path: String,
    title: String,
    artist: String,
    album: String,
    duration_s: f64,
    cover_key: String,
    ytmusic_id: String,
    cover_url: String,
}

impl Song {
    fn track(self, covers_dir: &Path) -> Option<Track> {
        let some = |text: String| Some(text).filter(|t| !t.is_empty());
        let (id, source, cover_url) = if self.ytmusic_id.is_empty() {
            if self.path.is_empty() {
                return None;
            }
            (
                repo::local_id(&self.path),
                TrackRef::Local { path: self.path },
                covers::url(covers_dir, &self.cover_key),
            )
        } else {
            (
                format!("ytmusic:{}", self.ytmusic_id),
                TrackRef::Stream {
                    video_id: self.ytmusic_id,
                },
                some(self.cover_url),
            )
        };
        Some(Track {
            id,
            source,
            title: self.title,
            artists: some(self.artist).into_iter().collect(),
            album: some(self.album),
            duration_ms: Some((self.duration_s * 1000.0) as u32).filter(|d| *d > 0),
            cover_url,
            cover_key: some(self.cover_key),
        })
    }
}

fn account_list(connection: &mut Connection, remote_id: &str, name: &str) -> AppResult<u32> {
    let find = |c: &mut Connection| {
        c.query_row(
            "SELECT id FROM playlists WHERE ytmusic_playlist_id = ?1",
            [remote_id],
            |r| r.get::<_, u32>(0),
        )
        .optional()
    };
    if let Some(id) = find(connection)? {
        return Ok(id);
    }
    playlists::import(connection, remote_id, name, &[])?;
    find(connection)?.ok_or(AppError::NotFound)
}

pub fn import(connection: &mut Connection, source: &Path) -> AppResult<()> {
    if !source.exists() {
        return Ok(());
    }
    let lists: Vec<List> = serde_json::from_slice(&std::fs::read(source)?)?;
    let covers_dir = source.with_file_name("covers");
    let own = source.with_file_name("playlist_covers");
    for list in lists {
        let tracks: Vec<Track> = list
            .tracks
            .into_iter()
            .filter_map(|song| song.track(&covers_dir))
            .collect();
        let id = if list.system_kind == "favorites" {
            playlists::favorites_id(connection)?
        } else if list.ytmusic_playlist_id.is_empty() {
            playlists::create(connection, &list.name)?
        } else {
            // Puede que ya se haya importado en v6: entonces solo se completa.
            account_list(connection, &list.ytmusic_playlist_id, &list.name)?
        };
        playlists::add(connection, id, tracks)?;
        // Las portadas de v5 viven en la misma carpeta: basta el nombre del archivo.
        if let Some(file) = Path::new(&list.cover_path).file_name() {
            let file = file.to_string_lossy();
            if own.join(file.as_ref()).exists() {
                playlists::set_cover(connection, id, Some(&file))?;
            }
        }
    }
    Ok(())
}
