//! Secciones "para ti" calculadas solo con el historial local.

use std::collections::HashSet;

use rusqlite::Connection;

use crate::error::AppResult;
use crate::model::{Collection, CollectionKind, Entry, Section, Track, TrackRef};

const SHOWN: u32 = 12;
/// Artistas de cada origen: los más escuchados y los de la biblioteca.
const EACH: usize = 15;
pub const ARTISTS: &str = "explore.topArtists";

fn tracks(connection: &Connection, order: &str) -> AppResult<Vec<Track>> {
    // `order` es siempre una constante de este módulo.
    let sql = format!("SELECT track FROM play_history GROUP BY track_id ORDER BY {order} LIMIT ?1");
    let mut statement = connection.prepare(&sql)?;
    let rows = statement.query_map([SHOWN], |r| r.get::<_, String>(0))?;
    let mut found = Vec::new();
    for row in rows {
        found.push(serde_json::from_str(&row?)?);
    }
    Ok(found)
}

fn section(key: &str, items: Vec<Entry>) -> Section {
    Section {
        title: String::new(),
        title_key: Some(key.to_owned()),
        items,
    }
}

fn mix(track: Track) -> Option<Entry> {
    let TrackRef::Stream { video_id } = track.source else {
        return None;
    };
    Some(Entry::Collection {
        collection: Collection {
            id: format!("RDAMVM{video_id}"),
            params: None,
            kind: CollectionKind::Mix,
            title: track.title,
            subtitle: track.artists.join(", "),
            cover_url: track.cover_url,
        },
    })
}

fn names(connection: &Connection, sql: &str) -> AppResult<Vec<String>> {
    let mut statement = connection.prepare(sql)?;
    let rows = statement.query_map([EACH * 2], |r| r.get(0))?;
    Ok(rows.collect::<Result<_, _>>()?)
}

/// Primero los más escuchados; después, los que tienen más canciones en la biblioteca.
fn top_artists(connection: &Connection) -> AppResult<Vec<Entry>> {
    let heard = names(
        connection,
        "SELECT artist FROM play_history WHERE artist <> ''
         GROUP BY artist ORDER BY count(*) DESC, max(id) DESC LIMIT ?1",
    )?;
    let owned = names(
        connection,
        "SELECT artist FROM tracks WHERE artist <> ''
         GROUP BY artist ORDER BY count(*) DESC, artist LIMIT ?1",
    )?;
    let mut seen = HashSet::new();
    let mut found = Vec::new();
    for source in [heard, owned] {
        let new = source
            .into_iter()
            .filter(|name| seen.insert(name.trim().to_lowercase()))
            .take(EACH);
        found.extend(new);
    }
    Ok(found.into_iter().map(artist).collect())
}

fn artist(name: String) -> Entry {
    Entry::Collection {
        collection: Collection {
            id: name.clone(),
            params: None,
            kind: CollectionKind::Search,
            title: name,
            subtitle: String::new(),
            cover_url: None,
        },
    }
}

pub fn sections(connection: &mut Connection) -> AppResult<Vec<Section>> {
    let recent = tracks(connection, "max(played_at) DESC, max(id) DESC")?;
    let frequent = tracks(
        connection,
        "count(*) DESC, max(played_at) DESC, max(id) DESC",
    )?;
    let all = [
        section(ARTISTS, top_artists(connection)?),
        section(
            "explore.listenAgain",
            recent
                .into_iter()
                .map(|track| Entry::Track { track })
                .collect(),
        ),
        section(
            "explore.mixes",
            frequent.into_iter().filter_map(mix).collect(),
        ),
    ];
    Ok(all.into_iter().filter(|s| !s.items.is_empty()).collect())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::db::Db;
    use crate::history::{clear, count, record};

    fn track(id: &str, artist: &str) -> Track {
        Track {
            id: format!("ytmusic:{id}"),
            source: TrackRef::Stream {
                video_id: id.to_owned(),
            },
            title: id.to_owned(),
            artists: vec![artist.to_owned()],
            album: None,
            duration_ms: None,
            cover_url: None,
            cover_key: None,
        }
    }

    #[tokio::test]
    async fn builds_sections_from_plays_and_can_be_cleared() {
        let path = std::env::temp_dir().join(format!("meis-history-{}.db", std::process::id()));
        let db = Db::open(&path).expect("db");
        db.call(|c| {
            clear(c)?;
            for (id, artist) in [("a", "Ana"), ("b", "Beto"), ("a", "Ana")] {
                record(c, &track(id, artist))?;
            }
            let found = sections(c)?;
            let keys: Vec<_> = found
                .iter()
                .filter_map(|s| s.title_key.as_deref())
                .collect();
            assert_eq!(
                keys,
                ["explore.topArtists", "explore.listenAgain", "explore.mixes"]
            );
            assert_eq!(found[1].items.len(), 2);
            assert!(matches!(&found[0].items[0],
                Entry::Collection { collection } if collection.title == "Ana"));
            // Los de la biblioteca van detrás, sin repetir y con más canciones primero.
            for (path, artist) in [("1", "ana"), ("2", "Carla"), ("3", "Dora"), ("4", "Dora")] {
                c.execute(
                    "INSERT INTO tracks VALUES(?1, '', '', ?2, '', '', 0, 0, 0, '')",
                    [path, artist],
                )?;
            }
            let titles: Vec<_> = top_artists(c)?
                .into_iter()
                .filter_map(|e| match e {
                    Entry::Collection { collection } => Some(collection.title),
                    Entry::Track { .. } => None,
                })
                .collect();
            assert_eq!(titles, ["Ana", "Beto", "Dora", "Carla"]);
            c.execute("DELETE FROM tracks", [])?;
            clear(c)?;
            assert_eq!(count(c)?, 0);
            assert!(sections(c)?.is_empty());
            Ok(())
        })
        .await
        .expect("history");
    }
}
