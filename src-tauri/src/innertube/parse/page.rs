//! Una respuesta cualquiera de `browse` a secciones.

use serde_json::Value;

use super::items::{entry, ITEM_RENDERERS};
use super::{collect, cover, text};
use crate::model::{Entry, Page, Section, TrackRef};

const SHELVES: [&str; 4] = [
    "musicCarouselShelfRenderer",
    "musicShelfRenderer",
    "musicPlaylistShelfRenderer",
    "gridRenderer",
];

const HEADERS: [&str; 4] = [
    "musicResponsiveHeaderRenderer",
    "musicDetailHeaderRenderer",
    "musicImmersiveHeaderRenderer",
    "musicVisualHeaderRenderer",
];

/// Los que solo lleva un artista: su `thumbnail` es la portada ancha, no su foto.
const ARTIST_HEADERS: [&str; 2] = ["musicImmersiveHeaderRenderer", "musicVisualHeaderRenderer"];
/// La original puede pasar de 2800 píxeles.
const BANNER_SIZE: &str = "=w1440-h600";

pub fn entries(node: &Value) -> Vec<Entry> {
    let mut rows = Vec::new();
    collect(node, &ITEM_RENDERERS, &mut rows);
    rows.into_iter()
        .filter_map(|(renderer, value)| entry(renderer, value))
        .collect()
}

fn shelf_title(shelf: &Value) -> String {
    let carousel = &shelf["header"]["musicCarouselShelfBasicHeaderRenderer"]["title"];
    let grid = &shelf["header"]["gridHeaderRenderer"]["title"];
    [carousel, grid, &shelf["title"]]
        .into_iter()
        .map(text)
        .find(|title| !title.is_empty())
        .unwrap_or_default()
}

pub fn page(response: &Value) -> Page {
    let mut headers = Vec::new();
    collect(response, &HEADERS, &mut headers);
    let header = headers.first().map(|(_, value)| *value);
    let artist = headers
        .first()
        .filter(|(name, _)| ARTIST_HEADERS.contains(name))
        .map(|(_, value)| *value);
    let mut shelves = Vec::new();
    collect(response, &SHELVES, &mut shelves);
    let mut page = Page {
        title: header.map(|h| text(&h["title"])).filter(|t| !t.is_empty()),
        subtitle: header
            .map(|h| text(&h["straplineTextOne"]))
            .filter(|t| !t.is_empty()),
        cover_url: match artist {
            Some(h) => cover(&h["foregroundThumbnail"]),
            None => header.and_then(header_cover),
        },
        banner_url: artist
            .and_then(|h| cover(&h["thumbnail"]))
            .map(|url| banner(&url)),
        description: artist
            .map(|h| {
                text(&h["description"])
                    .replace('\u{200b}', "")
                    .trim()
                    .to_owned()
            })
            .filter(|t| !t.is_empty()),
        sections: shelves
            .into_iter()
            .map(|(_, shelf)| Section {
                title: shelf_title(shelf),
                title_key: None,
                items: entries(shelf),
            })
            .filter(|section| !section.items.is_empty())
            .collect(),
        continuation: None,
    };
    fill_from_header(&mut page);
    page
}

/// La cabecera de un álbum trae también la foto del artista: manda la portada.
fn header_cover(header: &Value) -> Option<String> {
    cover(&header["thumbnail"]).or_else(|| cover(header))
}

/// Mismo recorte, a un tamaño razonable.
fn banner(url: &str) -> String {
    let Some((base, options)) = url.split_once("=w") else {
        return url.to_owned();
    };
    let crop = options.splitn(3, '-').nth(2).unwrap_or("l90-rj");
    format!("{base}{BANNER_SIZE}-{crop}")
}

/// Las filas de un álbum no repiten portada, artista ni nombre del disco.
fn fill_from_header(page: &mut Page) {
    let (Some(title), Some(artist)) = (page.title.clone(), page.subtitle.clone()) else {
        return;
    };
    for item in page.sections.iter_mut().flat_map(|s| s.items.iter_mut()) {
        let Entry::Track { track } = item else {
            continue;
        };
        if matches!(track.source, TrackRef::Stream { .. }) && track.cover_url.is_none() {
            track.cover_url.clone_from(&page.cover_url);
            track.album.get_or_insert_with(|| title.clone());
            if track.artists.is_empty() {
                track.artists.push(artist.clone());
            }
        }
    }
}

#[cfg(test)]
mod tests;
