//! Secciones "para ti" calculadas solo con el historial local.

use rusqlite::Connection;

use crate::error::AppResult;
use crate::model::{Collection, CollectionKind, Entry, Section, Track, TrackRef};

const SHOWN: u32 = 12;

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

fn top_artists(connection: &Connection) -> AppResult<Vec<Entry>> {
    let mut statement = connection.prepare(
        "SELECT artist FROM play_history WHERE artist <> ''
         GROUP BY artist ORDER BY count(*) DESC, max(id) DESC LIMIT ?1",
    )?;
    let rows = statement.query_map([SHOWN], |r| r.get::<_, String>(0))?;
    let mut artists = Vec::new();
    for row in rows {
        let name = row?;
        artists.push(Entry::Collection {
            collection: Collection {
                id: name.clone(),
                params: None,
                kind: CollectionKind::Search,
                title: name,
                subtitle: String::new(),
                cover_url: None,
            },
        });
    }
    Ok(artists)
}

pub fn sections(connection: &mut Connection) -> AppResult<Vec<Section>> {
    let recent = tracks(connection, "max(id) DESC")?;
    let frequent = tracks(connection, "count(*) DESC, max(id) DESC")?;
    let all = [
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
        section("explore.topArtists", top_artists(connection)?),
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
                ["explore.listenAgain", "explore.mixes", "explore.topArtists"]
            );
            assert_eq!(found[0].items.len(), 2);
            assert!(matches!(&found[2].items[0],
                Entry::Collection { collection } if collection.title == "Ana"));
            clear(c)?;
            assert_eq!(count(c)?, 0);
            assert!(sections(c)?.is_empty());
            Ok(())
        })
        .await
        .expect("history");
    }
}
