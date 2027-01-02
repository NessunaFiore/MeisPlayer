//! Ways of losing or repeating something that ordinary use runs into.

use super::local::tests::database;
use super::local::{exchange, prepare, set_aside, start_over, Now};
use super::state::tests::song;
use super::state::Shared;
use crate::library::playlists;
use rusqlite::Connection;

fn on(device: &str, at: i64) -> Now {
    Now {
        device: device.to_owned(),
        name: device.to_owned(),
        resume: None,
        playing: false,
        at,
    }
}

fn mix(db: &mut Connection, name: &str, songs: &[&str]) -> u32 {
    let id = playlists::create(db, name).expect("create");
    playlists::add(db, id, songs.iter().map(|s| song(s)).collect()).expect("add");
    id
}

fn named(db: &Connection) -> Vec<String> {
    let mut all = db
        .prepare(
            "SELECT p.name || ':' || (SELECT COUNT(*) FROM playlist_items i WHERE i.playlist_id = p.id)
             FROM playlists p WHERE p.system_kind IS NULL ORDER BY p.name",
        )
        .expect("prepare");
    let rows = all.query_map([], |r| r.get(0)).expect("query");
    rows.map(|r| r.expect("row")).collect()
}

fn favorites(db: &mut Connection) -> usize {
    let id = playlists::favorites_id(db).expect("favorites");
    playlists::tracks(db, id).expect("tracks").len()
}

fn live(copy: &Shared) -> usize {
    copy.lists["favorites"].live().len()
}

#[test]
fn an_old_deletion_does_not_take_a_list_made_offline() {
    let (mut a, mut b) = (database(), database());
    exchange(&mut a, &[], &on("a", 1)).expect("a");
    exchange(&mut b, &[], &on("b", 2)).expect("b");
    let id = mix(&mut a, "Gym", &["x"]);
    prepare(&mut a, &on("a", 10)).expect("a");
    playlists::delete(&mut a, id).expect("delete");
    let from_a = prepare(&mut a, &on("a", 20)).expect("a");
    mix(&mut b, "Gym", &["one", "two"]);
    prepare(&mut b, &on("b", 30)).expect("b");
    exchange(&mut b, &[from_a], &on("b", 40)).expect("b");
    assert_eq!(named(&b), ["Gym:2"]);
}

#[test]
fn a_renamed_list_that_already_arrived_another_way_is_not_repeated() {
    let (mut a, mut b) = (database(), database());
    exchange(&mut a, &[], &on("a", 1)).expect("a");
    let id = mix(&mut a, "Old", &["x"]);
    prepare(&mut a, &on("a", 10)).expect("a");
    playlists::rename(&mut a, id, "New").expect("rename");
    let from_a = prepare(&mut a, &on("a", 20)).expect("a");
    mix(&mut b, "New", &["x", "y"]);
    let from_b = exchange(&mut b, std::slice::from_ref(&from_a), &on("b", 30)).expect("b");
    assert_eq!(named(&b), ["New:2"]);
    let back = exchange(&mut a, &[from_b.upload], &on("a", 40)).expect("a");
    assert_eq!(named(&a), ["New:2"]);
    exchange(&mut b, &[back.upload], &on("b", 50)).expect("b");
    assert_eq!(named(&b), ["New:2"]);
}

#[test]
fn two_devices_naming_the_same_list_at_once_end_with_one() {
    let (mut a, mut b) = (database(), database());
    exchange(&mut a, &[], &on("a", 1)).expect("a");
    exchange(&mut b, &[], &on("b", 1)).expect("b");
    mix(&mut a, "Road", &["x"]);
    mix(&mut b, "road ", &["y"]);
    let from_a = prepare(&mut a, &on("a", 10)).expect("a");
    let from_b = prepare(&mut b, &on("b", 10)).expect("b");
    let next_a = exchange(&mut a, &[from_b], &on("a", 20)).expect("a");
    let next_b = exchange(&mut b, &[from_a], &on("b", 20)).expect("b");
    exchange(&mut a, &[next_b.upload], &on("a", 30)).expect("a");
    exchange(&mut b, &[next_a.upload], &on("b", 30)).expect("b");
    for db in [&a, &b] {
        assert_eq!(named(db).len(), 1, "{:?}", named(db));
        assert!(named(db)[0].ends_with(":2"));
    }
}

#[test]
fn two_lists_with_one_name_on_the_same_device_stay_two() {
    let (mut a, mut b) = (database(), database());
    mix(&mut a, "Mix", &["x"]);
    mix(&mut a, "Mix", &["y", "z"]);
    let from_a = exchange(&mut a, &[], &on("a", 10)).expect("a");
    let from_b = exchange(&mut b, &[from_a.upload], &on("b", 20)).expect("b");
    assert_eq!(named(&b).len(), 2);
    exchange(&mut a, &[from_b.upload], &on("a", 30)).expect("a");
    assert_eq!(named(&a).len(), 2);
}

#[test]
fn coming_back_does_not_bring_back_what_was_removed() {
    let (mut a, mut b) = (database(), database());
    let id = playlists::favorites_id(&mut a).expect("favorites");
    playlists::add(&mut a, id, vec![song("x"), song("y")]).expect("add");
    let from_a = exchange(&mut a, &[], &on("a", 10)).expect("a");
    exchange(&mut b, &[from_a.upload], &on("b", 20)).expect("b");
    assert_eq!(favorites(&mut b), 2);
    set_aside(&mut b).expect("leave");
    playlists::remove(&mut a, id, &song("x").id).expect("remove");
    let from_a = prepare(&mut a, &on("a", 30)).expect("a");
    exchange(&mut b, std::slice::from_ref(&from_a), &on("b", 40)).expect("b");
    assert_eq!(favorites(&mut b), 1, "what A removed is gone");
    // Another group is a plain union.
    set_aside(&mut b).expect("leave");
    let mut c = database();
    start_over(&mut c).expect("new group");
    let from_c = exchange(&mut c, &[], &on("c", 50)).expect("c");
    exchange(&mut b, &[from_c.upload], &on("b", 60)).expect("b");
    assert_eq!(favorites(&mut b), 1);
}

fn file() -> crate::model::Track {
    let mut local = song("file");
    local.id = "local:C:/music/file.mp3".to_owned();
    local.source = crate::model::TrackRef::Local {
        path: "C:/music/file.mp3".to_owned(),
    };
    local
}

#[test]
fn forgetting_what_a_file_was_is_not_removing_the_song() {
    let mut a = database();
    let id = playlists::favorites_id(&mut a).expect("favorites");
    playlists::add(&mut a, id, vec![file()]).expect("add");
    a.execute(
        "INSERT INTO link_items VALUES('phone', ?1, 0, 'local:C:/music/file.mp3', 'ytmusic:abc')",
        [id],
    )
    .expect("pair");
    assert_eq!(live(&prepare(&mut a, &on("a", 10)).expect("a")), 1);
    crate::link::forget(&mut a, "phone").expect("unlink");
    assert_eq!(live(&prepare(&mut a, &on("a", 20)).expect("a")), 1);
}

#[test]
fn an_import_deleted_and_made_again_survives_everywhere() {
    let (mut a, mut b) = (database(), database());
    let source = |db: &Connection, id: u32| {
        db.execute(
            "UPDATE playlists SET ytmusic_playlist_id = 'PL1' WHERE id = ?1",
            [id],
        )
        .expect("source");
    };
    let id = mix(&mut a, "Top", &["x"]);
    source(&a, id);
    let from_a = exchange(&mut a, &[], &on("a", 10)).expect("a");
    exchange(&mut b, &[from_a.upload], &on("b", 20)).expect("b");
    // Several times: the order of the ids, which is random, must not matter.
    let mut old = id;
    for turn in 0..8 {
        playlists::delete(&mut a, old).expect("delete");
        prepare(&mut a, &on("a", 30 + turn * 10)).expect("a");
        old = mix(&mut a, "Top", &["x"]);
        source(&a, old);
        let from_a = prepare(&mut a, &on("a", 31 + turn * 10)).expect("a");
        let from_b = exchange(&mut b, &[from_a], &on("b", 32 + turn * 10)).expect("b");
        exchange(&mut a, &[from_b.upload], &on("a", 33 + turn * 10)).expect("a");
        assert_eq!(named(&a), ["Top:1"]);
        assert_eq!(named(&b), ["Top:1"]);
    }
}

#[test]
fn files_of_a_list_that_joins_another_are_kept() {
    let mut a = database();
    for name in ["One", "Two"] {
        let id = mix(&mut a, name, &[]);
        let mut own = file();
        own.id = format!("local:C:/music/{name}.mp3");
        own.title = name.to_owned();
        playlists::add(&mut a, id, vec![own]).expect("add");
    }
    let mut copy = exchange(&mut a, &[], &on("a", 10)).expect("a").upload;
    let uids: Vec<String> = copy
        .lists
        .keys()
        .filter(|u| *u != "favorites")
        .cloned()
        .collect();
    copy.unite(&uids[0], &uids[1]);
    exchange(&mut a, &[copy], &on("b", 20)).expect("a");
    assert_eq!(named(&a).len(), 1);
    assert!(named(&a)[0].ends_with(":2"), "{:?}", named(&a));
}

#[test]
fn deleting_one_half_keeps_the_songs_of_the_other() {
    // Several times: which id is the smaller one is random.
    for _ in 0..12 {
        let (mut a, mut b, mut c) = (database(), database(), database());
        mix(&mut a, "Rock", &[]);
        let from_a = exchange(&mut a, &[], &on("a", 1)).expect("a").upload;
        exchange(&mut b, &[from_a], &on("b", 2)).expect("b");
        mix(&mut c, "Rock", &["one", "two"]);
        let from_c = exchange(&mut c, &[], &on("c", 3)).expect("c").upload;
        exchange(&mut a, &[from_c], &on("a", 4)).expect("a");
        b.execute("DELETE FROM playlists WHERE system_kind IS NULL", [])
            .expect("delete");
        let from_b = prepare(&mut b, &on("b", 5)).expect("b");
        exchange(&mut a, &[from_b], &on("a", 6)).expect("a");
        assert_eq!(named(&a), ["Rock:2"]);
    }
}

#[test]
fn a_list_renamed_on_both_by_the_live_link_is_not_repeated() {
    for _ in 0..12 {
        let (mut a, mut b) = (database(), database());
        exchange(&mut a, &[], &on("a", 1)).expect("a");
        exchange(&mut b, &[], &on("b", 2)).expect("b");
        let (here, there) = (mix(&mut a, "Old", &["x"]), mix(&mut b, "Old", &["x"]));
        let stale = prepare(&mut b, &on("b", 3)).expect("b");
        playlists::rename(&mut a, here, "New").expect("rename");
        playlists::rename(&mut b, there, "New").expect("rename");
        let mut last = exchange(&mut a, &[stale], &on("a", 4)).expect("a").upload;
        for at in [10, 20, 30] {
            let from_b = exchange(&mut b, &[last], &on("b", at)).expect("b").upload;
            last = exchange(&mut a, &[from_b], &on("a", at + 1))
                .expect("a")
                .upload;
        }
        assert_eq!(named(&a), ["New:1"]);
        assert_eq!(named(&b), ["New:1"]);
    }
}

#[test]
fn what_is_deleted_out_of_the_group_is_not_deleted_for_the_group() {
    let (mut a, mut b) = (database(), database());
    mix(&mut a, "Gym", &["x"]);
    let from_a = exchange(&mut a, &[], &on("a", 1)).expect("a").upload;
    exchange(&mut b, std::slice::from_ref(&from_a), &on("b", 2)).expect("b");
    set_aside(&mut b).expect("leave");
    b.execute("DELETE FROM playlists WHERE system_kind IS NULL", [])
        .expect("delete");
    let from_b = exchange(&mut b, &[from_a], &on("b", 3)).expect("b").upload;
    exchange(&mut a, &[from_b], &on("a", 4)).expect("a");
    assert_eq!(named(&a), ["Gym:1"]);
    assert_eq!(named(&b), ["Gym:1"]);
}
