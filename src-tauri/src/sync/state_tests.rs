use super::*;

pub(crate) fn song(id: &str) -> Track {
    Track {
        id: format!("ytmusic:{id}"),
        source: TrackRef::Stream {
            video_id: id.to_owned(),
        },
        title: id.to_owned(),
        artists: vec!["Ana".to_owned()],
        album: None,
        duration_ms: Some(200_000),
        cover_url: None,
        cover_key: None,
    }
}

fn list(entries: &[(&str, i64, bool)], order: &[&str], ordered_at: i64) -> Shared {
    let items = entries
        .iter()
        .map(|(id, at, removed)| {
            let item = Item {
                at: *at,
                removed: *removed,
                track: Some(song(id)),
            };
            (format!("ytmusic:{id}"), item)
        })
        .collect();
    let list = List {
        name: "Mix".to_owned(),
        items,
        order: order.iter().map(|id| format!("ytmusic:{id}")).collect(),
        ordered_at,
        ..List::default()
    };
    Shared {
        lists: [("u".to_owned(), list)].into(),
        ..Shared::default()
    }
}

fn titles(state: &Shared) -> Vec<String> {
    state.lists["u"]
        .live()
        .into_iter()
        .map(|t| t.title.clone())
        .collect()
}

fn both_ways(a: &Shared, b: &Shared) -> Shared {
    let (mut ab, mut ba) = (a.clone(), b.clone());
    ab.merge(b);
    ba.merge(a);
    assert_eq!(ab, ba, "the order of merging does not matter");
    let again = ab.clone();
    ab.merge(b);
    assert_eq!(ab, again, "merging twice changes nothing");
    ab
}

#[test]
fn lists_join_and_what_was_removed_stays_removed() {
    let old = list(&[("a", 1, false), ("b", 1, false)], &["a", "b"], 1);
    let removed = list(
        &[("a", 1, false), ("b", 5, true), ("c", 3, false)],
        &["a", "c"],
        1,
    );
    assert_eq!(titles(&both_ways(&old, &removed)), ["a", "c"]);
}

#[test]
fn the_latest_order_wins_and_newcomers_go_last() {
    let first = list(&[("a", 1, false), ("b", 1, false)], &["b", "a"], 9);
    let second = list(
        &[("a", 1, false), ("b", 1, false), ("c", 2, false)],
        &["a", "b", "c"],
        2,
    );
    assert_eq!(titles(&both_ways(&first, &second)), ["b", "a", "c"]);
}

#[test]
fn a_deleted_list_stays_deleted() {
    let alive = list(&[("a", 9, false)], &["a"], 9);
    let mut gone = list(&[("a", 1, false)], &["a"], 1);
    gone.lists.get_mut("u").expect("list").deleted = true;
    assert!(both_ways(&alive, &gone).lists["u"].deleted);
}

#[test]
fn clearing_history_drops_older_plays_everywhere() {
    let mut heard = Shared::default();
    heard.add_play(10, song("a"));
    heard.add_play(30, song("b"));
    let cleared = Shared {
        cleared_at: 20,
        ..Shared::default()
    };
    let merged = both_ways(&heard, &cleared);
    let left: Vec<_> = merged
        .plays
        .values()
        .map(|p| p.track.title.as_str())
        .collect();
    assert_eq!(left, ["b"]);
}

#[test]
fn local_files_and_private_covers_never_travel() {
    let mut local = song("x");
    local.source = TrackRef::Local {
        path: "C:/Users/me/x.mp3".to_owned(),
    };
    assert_eq!(portable(&local), None);
    let mut online = song("y");
    online.cover_url = Some("http://cover.localhost/abc".to_owned());
    online.cover_key = Some("abc".to_owned());
    let clean = portable(&online).expect("stream");
    assert_eq!((clean.cover_url, clean.cover_key), (None, None));
}
