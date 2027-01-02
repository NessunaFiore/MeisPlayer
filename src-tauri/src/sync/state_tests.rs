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
                stamp: Stamp::new("pc", *at),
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

fn named(name: &str, stamp: Stamp) -> Shared {
    let list = List {
        name: name.to_owned(),
        named: stamp,
        ..List::default()
    };
    Shared {
        lists: [("u".to_owned(), list)].into(),
        ..Shared::default()
    }
}

#[test]
fn a_name_changed_on_two_devices_is_offered_and_the_latest_is_used() {
    let base = Stamp::new("pc", 100);
    let (mut on_pc, mut on_phone) = (base.clone(), base);
    on_pc.touch("pc", 200);
    on_phone.touch("phone", 300);
    let (mut mine, theirs) = (named("Road", on_pc), named("Trip", on_phone));
    let found = mine.merge(&theirs);
    assert_eq!(mine.lists["u"].name, "Trip");
    assert_eq!(found.len(), 1);
    let options = &found[0].options;
    assert_eq!(
        (&options[0].value, options[0].by.as_str(), options[0].at),
        (&"Trip".into(), "phone", 300)
    );
    assert_eq!(
        (&options[1].value, options[1].by.as_str()),
        (&"Road".into(), "pc")
    );
    assert!(mine.merge(&theirs).is_empty(), "asked once");
}

#[test]
fn different_songs_added_are_all_kept_without_asking() {
    let mut mine = list(&[("a", 10, false)], &["a"], 10);
    let mut theirs = list(&[("b", 20, false)], &["b"], 20);
    theirs
        .lists
        .get_mut("u")
        .expect("list")
        .items
        .values_mut()
        .for_each(|i| i.stamp = Stamp::new("phone", 20));
    assert!(mine.merge(&theirs).is_empty());
    assert_eq!(titles(&mine), ["b", "a"]);
}

#[test]
fn removing_and_adding_back_the_same_song_is_offered() {
    let base = list(&[("a", 10, false)], &["a"], 10);
    let change = |by: &str, at: i64, removals: &[bool]| {
        let mut copy = base.clone();
        let items = &mut copy.lists.get_mut("u").expect("list").items;
        let item = items.get_mut("ytmusic:a").expect("item");
        for (removed, at) in removals.iter().zip(at..) {
            item.removed = *removed;
            item.stamp.touch(by, at);
        }
        copy
    };
    let (mut removed, again) = (
        change("pc", 50, &[true]),
        change("phone", 70, &[true, false]),
    );
    let found = removed.merge(&again);
    assert_eq!((found.len(), found[0].kind), (1, Kind::Song));
    assert_eq!(titles(&removed), ["a"]);
    // Removing something the other device did not touch is just a removal.
    let mut plain = base.clone();
    assert!(plain.merge(&change("pc", 50, &[true])).is_empty());
    assert!(titles(&plain).is_empty());
}
