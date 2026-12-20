//! Cada tipo de tarjeta o fila a una `Entry`.

use serde_json::Value;

use super::{cover, duration_ms, page_type, runs, text};
use crate::model::{Collection, CollectionKind, Entry, Track, TrackRef};

/// `primary` es cuántos de los textos pertenecen a la columna del artista: solo de
/// ellos se toma un artista sin enlace (las demás traen reproducciones o fechas).
fn track(video_id: &str, title: String, details: &[Value], primary: usize, node: &Value) -> Track {
    let mut artists = Vec::new();
    let mut unlinked = None;
    let mut album = None;
    let mut duration = None;
    for (index, run) in details.iter().enumerate() {
        let value = run["text"].as_str().unwrap_or_default();
        match page_type(&run["navigationEndpoint"]) {
            "MUSIC_PAGE_TYPE_ARTIST" | "MUSIC_PAGE_TYPE_USER_CHANNEL" => {
                artists.push(value.to_owned());
            }
            "MUSIC_PAGE_TYPE_ALBUM" => album = Some(value.to_owned()),
            _ => match duration_ms(value) {
                Some(ms) => duration = Some(ms),
                None if index < primary && unlinked.is_none() && value.trim().len() > 1 => {
                    unlinked = Some(value.to_owned());
                }
                None => {}
            },
        }
    }
    if artists.is_empty() {
        artists.extend(unlinked);
    }
    Track {
        id: format!("ytmusic:{video_id}"),
        source: TrackRef::Stream {
            video_id: video_id.to_owned(),
        },
        title,
        artists,
        album,
        duration_ms: duration,
        cover_url: cover(&node["thumbnail"]).or_else(|| cover(&node["thumbnailRenderer"])),
        cover_key: None,
    }
}

fn kind_of(endpoint: &Value) -> Option<CollectionKind> {
    Some(match page_type(endpoint) {
        "MUSIC_PAGE_TYPE_ALBUM" | "MUSIC_PAGE_TYPE_AUDIOBOOK" => CollectionKind::Album,
        "MUSIC_PAGE_TYPE_ARTIST" | "MUSIC_PAGE_TYPE_USER_CHANNEL" => CollectionKind::Artist,
        "MUSIC_PAGE_TYPE_PLAYLIST" => CollectionKind::Playlist,
        _ => return None,
    })
}

fn collection(endpoint: &Value, title: String, subtitle: String, node: &Value) -> Option<Entry> {
    let (id, params, kind) = if let Some(kind) = kind_of(endpoint) {
        let browse = &endpoint["browseEndpoint"];
        (
            browse["browseId"].as_str()?.to_owned(),
            browse["params"].as_str(),
            kind,
        )
    } else {
        let list = endpoint["watchPlaylistEndpoint"]["playlistId"].as_str()?;
        if list.starts_with("RD") {
            (list.to_owned(), None, CollectionKind::Mix)
        } else {
            (format!("VL{list}"), None, CollectionKind::Playlist)
        }
    };
    Some(Entry::Collection {
        collection: Collection {
            id,
            params: params.map(str::to_owned),
            kind,
            title,
            subtitle,
            cover_url: cover(&node["thumbnailRenderer"]).or_else(|| cover(&node["thumbnail"])),
        },
    })
}

fn list_item(row: &Value) -> Option<Entry> {
    let column =
        |name: &str, renderer: &str, index: usize| row[name][index][renderer]["text"].clone();
    let flex = |index| {
        column(
            "flexColumns",
            "musicResponsiveListItemFlexColumnRenderer",
            index,
        )
    };
    let head = flex(0);
    let title = runs(&head).first()?["text"].as_str()?.to_owned();
    let columns = row["flexColumns"].as_array().map_or(0, Vec::len);
    let primary = runs(&flex(1)).len();
    let mut details: Vec<Value> = (1..columns).flat_map(|i| runs(&flex(i)).to_vec()).collect();
    let fixed = column(
        "fixedColumns",
        "musicResponsiveListItemFixedColumnRenderer",
        0,
    );
    details.extend(runs(&fixed).to_vec());
    let video = row["playlistItemData"]["videoId"]
        .as_str()
        .or_else(|| runs(&head)[0]["navigationEndpoint"]["watchEndpoint"]["videoId"].as_str());
    match video {
        Some(id) => Some(Entry::Track {
            track: track(id, title, &details, primary, row),
        }),
        None => {
            let subtitle = details.iter().filter_map(|r| r["text"].as_str()).collect();
            collection(&row["navigationEndpoint"], title, subtitle, row)
        }
    }
}

fn two_row(card: &Value) -> Option<Entry> {
    let title = text(&card["title"]);
    let endpoint = &card["navigationEndpoint"];
    match endpoint["watchEndpoint"]["videoId"].as_str() {
        Some(id) => Some(Entry::Track {
            track: track(
                id,
                title,
                runs(&card["subtitle"]),
                runs(&card["subtitle"]).len(),
                card,
            ),
        }),
        None => collection(endpoint, title, text(&card["subtitle"]), card),
    }
}

fn mood_button(button: &Value) -> Option<Entry> {
    let browse = &button["clickCommand"]["browseEndpoint"];
    Some(Entry::Collection {
        collection: Collection {
            id: browse["browseId"].as_str()?.to_owned(),
            params: browse["params"].as_str().map(str::to_owned),
            kind: CollectionKind::Mood,
            title: text(&button["buttonText"]),
            subtitle: String::new(),
            cover_url: None,
        },
    })
}

pub const ITEM_RENDERERS: [&str; 3] = [
    "musicResponsiveListItemRenderer",
    "musicTwoRowItemRenderer",
    "musicNavigationButtonRenderer",
];

pub fn entry(renderer: &str, node: &Value) -> Option<Entry> {
    match renderer {
        "musicResponsiveListItemRenderer" => list_item(node),
        "musicTwoRowItemRenderer" => two_row(node),
        _ => mood_button(node),
    }
}

/// Fila de la cola de reproducción de una radio.
pub fn panel_track(row: &Value) -> Option<Track> {
    let id = row["videoId"].as_str()?;
    let mut details = runs(&row["longBylineText"]).to_vec();
    let primary = details.len();
    details.extend(runs(&row["lengthText"]).to_vec());
    // Solo el título propio: los botones del menú también tienen un "title".
    let title = Some(text(&row["title"])).filter(|t| !t.is_empty())?;
    Some(track(id, title, &details, primary, row))
}
