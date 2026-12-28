use serde_json::{json, Value};

use super::*;
use crate::model::CollectionKind;

fn endpoint(page_type: &str, id: &str) -> Value {
    json!({ "browseEndpoint": { "browseId": id, "browseEndpointContextSupportedConfigs": {
        "browseEndpointContextMusicConfig": { "pageType": page_type } } } })
}

fn words(text: &str) -> Value {
    json!({ "runs": [{ "text": text }] })
}

#[test]
fn keeps_the_order_of_home_shelves_and_item_kinds() {
    let card = |title: &str, navigation: Value| {
        json!({ "musicTwoRowItemRenderer": { "title": words(title), "subtitle": words("Ana"),
            "navigationEndpoint": navigation } })
    };
    let shelf = |title: &str, items: Value| {
        json!({ "musicCarouselShelfRenderer": { "contents": items,
            "header": { "musicCarouselShelfBasicHeaderRenderer": { "title": words(title) } } } })
    };
    let response = json!({ "contents": [
        shelf("Zeta", json!([
            card("Disco", endpoint("MUSIC_PAGE_TYPE_ALBUM", "MPRE1")),
            card("Canción", json!({ "watchEndpoint": { "videoId": "v1" } })),
        ])),
        shelf("Alfa", json!([
            card("Mezcla", json!({ "watchPlaylistEndpoint": { "playlistId": "RDabc" } })),
        ])),
    ] });
    let page = page(&response);
    let titles: Vec<_> = page.sections.iter().map(|s| s.title.as_str()).collect();
    assert_eq!(titles, ["Zeta", "Alfa"]);
    assert!(matches!(&page.sections[0].items[0],
        Entry::Collection { collection } if collection.kind == CollectionKind::Album));
    assert!(matches!(&page.sections[0].items[1],
        Entry::Track { track } if track.artists == ["Ana"]));
    assert!(matches!(&page.sections[1].items[0],
        Entry::Collection { collection } if collection.kind == CollectionKind::Mix));
}

#[test]
fn an_album_uses_its_own_cover_and_not_the_artist_photo() {
    let photo = |url: &str| json!({ "musicThumbnailRenderer": { "thumbnail": { "thumbnails": [{ "url": url }] } } });
    let response = json!({ "header": { "musicResponsiveHeaderRenderer": {
        "straplineThumbnail": photo("artista"), "thumbnail": photo("disco") } } });
    assert_eq!(page(&response).cover_url.as_deref(), Some("disco"));
}

#[test]
fn an_artist_brings_banner_and_biography_only_if_they_exist() {
    let artist =
        |header: Value| page(&json!({ "header": { "musicImmersiveHeaderRenderer": header } }));
    let full = artist(
        json!({ "title": words("Ana"), "description": words("Banda\u{200b} de aquí. "),
        "thumbnail": { "thumbnails": [{ "url": "https://x/a=w2880-h1200-p-l90-rj" }] } }),
    );
    assert_eq!(
        full.banner_url.as_deref(),
        Some("https://x/a=w1440-h600-p-l90-rj")
    );
    assert_eq!(full.description.as_deref(), Some("Banda de aquí."));
    assert_eq!(full.cover_url, None);
    let bare = artist(json!({ "title": words("Ana") }));
    assert!(bare.banner_url.is_none() && bare.description.is_none());
}

#[test]
fn completes_album_rows_from_the_header() {
    let column = |name: &str, text: &str| json!({ name: { "text": words(text) } });
    let response = json!({
        "header": { "musicResponsiveHeaderRenderer": {
            "title": words("Disco"), "straplineTextOne": words("Ana") } },
        "contents": { "musicShelfRenderer": { "contents": [{ "musicResponsiveListItemRenderer": {
            "playlistItemData": { "videoId": "v2" },
            "flexColumns": [
                column("musicResponsiveListItemFlexColumnRenderer", "Uno"),
                column("musicResponsiveListItemFlexColumnRenderer", ""),
                column("musicResponsiveListItemFlexColumnRenderer", "312 K reproducciones")
            ],
            "fixedColumns": [column("musicResponsiveListItemFixedColumnRenderer", "2:01")]
        } }] } }
    });
    let page = page(&response);
    let Entry::Track { track } = &page.sections[0].items[0] else {
        panic!("se esperaba una pista");
    };
    assert_eq!(track.artists, ["Ana"]);
    assert_eq!(track.album.as_deref(), Some("Disco"));
    assert_eq!(track.duration_ms, Some(121_000));
}

#[test]
fn radio_rows_ignore_titles_from_their_menu() {
    let row = json!({
        "videoId": "v3",
        "menu": { "items": [{ "title": words("¿Te gusta esta canción?") }] },
        "title": words("Real"),
        "longBylineText": words("Ana"),
        "lengthText": words("1:00")
    });
    let track = crate::innertube::parse::panel_track(&row).expect("pista");
    assert_eq!(track.title, "Real");
    assert_eq!(track.artists, ["Ana"]);
}
