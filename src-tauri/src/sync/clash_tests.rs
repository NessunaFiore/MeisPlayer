//! Clashes, files that stand for songs, and living next to the live link.

use rusqlite::params;

use super::local::tests::{database, now_on, round};
use super::local::{choose, load, FAVORITES};
use super::state::tests::song;
use super::view::clashes;
use crate::library::playlists;
use crate::model::{Track, TrackRef};

fn file(title: &str) -> Track {
    let path = format!("C:/music/{title}.mp3");
    Track {
        id: format!("local:{path}"),
        source: TrackRef::Local { path },
        ..song(title)
    }
}

fn names(db: &mut rusqlite::Connection) -> Vec<String> {
    let all = playlists::list(db, std::path::Path::new(".")).expect("list");
    all.into_iter()
        .filter(|l| !l.favorites)
        .map(|l| l.name)
        .collect()
}

fn ids(db: &mut rusqlite::Connection, list: u32) -> Vec<String> {
    let tracks = playlists::tracks(db, list).expect("tracks");
    tracks.into_iter().map(|t| t.id).collect()
}

#[test]
fn the_answer_to_a_clash_reaches_every_device_and_is_asked_once() {
    let (mut a, mut b) = (database(), database());
    let list = playlists::create(&mut a, "Road").expect("create");
    let start = round(&mut a, 100, &[]).upload;
    round(&mut b, 110, &[start]);
    let there = playlists::list(&mut b, std::path::Path::new(".")).expect("list");
    let there = there.iter().find(|l| !l.favorites).expect("Road").id;
    playlists::rename(&mut a, list, "Trip").expect("rename");
    playlists::rename(&mut b, there, "Drive").expect("rename");
    let from_a = round(&mut a, 200, &[]).upload;
    let from_b = round(&mut b, 300, &[from_a]).upload;
    assert_eq!(names(&mut b), ["Drive"], "the latest is used meanwhile");

    let found = clashes(&load(&b).expect("load"));
    assert_eq!(found.len(), 1);
    assert_eq!(
        (found[0].kind.as_str(), found[0].options.len()),
        ("name", 2)
    );
    assert_eq!(found[0].options[0].value, "Drive");
    assert_eq!(found[0].options[1].value, "Trip");
    assert!(found[0].options.iter().all(|o| !o.device.is_empty()));
    // The other device meets the joined copy: nothing to ask there.
    round(&mut a, 400, &[from_b]);
    assert!(load(&a).expect("load").conflicts.is_empty());

    let now = now_on("b-device", 500);
    let chosen = choose(&mut b, &found[0].id, 1, &now)
        .expect("choose")
        .upload;
    assert_eq!(names(&mut b), ["Trip"]);
    assert!(load(&b).expect("load").conflicts.is_empty());
    round(&mut a, 600, &[chosen]);
    assert_eq!(names(&mut a), ["Trip"]);
    assert!(load(&a).expect("load").conflicts.is_empty());
}

#[test]
fn a_clash_is_forgotten_when_the_value_changes_again() {
    let (mut a, mut b) = (database(), database());
    let list = playlists::create(&mut a, "Road").expect("create");
    let start = round(&mut a, 100, &[]).upload;
    round(&mut b, 110, &[start]);
    let all = playlists::list(&mut b, std::path::Path::new(".")).expect("list");
    let there = all.iter().find(|l| !l.favorites).expect("Road").id;
    playlists::rename(&mut a, list, "Trip").expect("rename");
    playlists::rename(&mut b, there, "Drive").expect("rename");
    let from_a = round(&mut a, 200, &[]).upload;
    round(&mut b, 300, &[from_a]);
    playlists::rename(&mut b, there, "Final").expect("rename");
    round(&mut b, 400, &[]);
    assert!(load(&b).expect("load").conflicts.is_empty());
}

#[test]
fn lists_with_the_same_name_are_the_same_list() {
    // Also how a list copied by the live link meets its twin.
    let (mut a, mut b) = (database(), database());
    for (db, title) in [(&mut a, "one"), (&mut b, "two")] {
        let id = playlists::create(db, "Mix").expect("create");
        playlists::add(db, id, vec![song(title)]).expect("add");
    }
    let from_a = round(&mut a, 100, &[]).upload;
    let from_b = round(&mut b, 200, &[from_a]).upload;
    round(&mut a, 300, &[from_b]);
    for db in [&mut a, &mut b] {
        assert_eq!(names(db), ["Mix"]);
        let all = playlists::list(db, std::path::Path::new(".")).expect("list");
        assert!(all.iter().any(|l| l.name == "Mix" && l.tracks == 2));
        assert!(load(db).expect("load").conflicts.is_empty());
    }
}

#[test]
fn a_file_and_its_online_song_are_one_song() {
    let (mut a, mut b) = (database(), database());
    let fav_a = playlists::favorites_id(&mut a).expect("id");
    playlists::add(&mut a, fav_a, vec![file("one"), song("two")]).expect("add");
    let fav_b = playlists::favorites_id(&mut b).expect("id");
    playlists::add(&mut b, fav_b, vec![song("one")]).expect("add");
    let from_b = round(&mut b, 100, &[]).upload;
    let from_a = round(&mut a, 200, &[from_b]).upload;
    // The file stays, and the song is not added next to it.
    assert_eq!(ids(&mut a, fav_a).len(), 2);
    assert!(ids(&mut a, fav_a).contains(&file("one").id));
    assert!(!serde_json::to_string(&from_a)
        .expect("json")
        .contains("C:/music"));
    round(&mut b, 300, &[from_a]);
    assert_eq!(ids(&mut b, fav_b).len(), 2);

    // Removing the song there takes the file out of the list here.
    playlists::remove(&mut b, fav_b, "ytmusic:one").expect("remove");
    let removed = round(&mut b, 400, &[]).upload;
    round(&mut a, 500, &[removed]);
    assert_eq!(ids(&mut a, fav_a), ["ytmusic:two"]);
}

#[test]
fn a_downloaded_file_travels_as_the_song_it_came_from() {
    let mut a = database();
    let download = serde_json::json!({ "title": "one", "artist": "Ana", "videoId": "abcdefghijk" });
    let downloaded = file("one");
    let TrackRef::Local { path } = &downloaded.source else {
        panic!("a file")
    };
    a.execute(
        "INSERT INTO downloads(song, format, path, failed, reason, date) VALUES(?1, 'mp3', ?2, 0, '', '')",
        params![download.to_string(), path],
    )
    .expect("download");
    let fav = playlists::favorites_id(&mut a).expect("id");
    playlists::add(&mut a, fav, vec![downloaded.clone()]).expect("add");
    let first = round(&mut a, 100, &[]).upload;
    let items = &first.lists[FAVORITES].items;
    assert!(items.contains_key("ytmusic:abcdefghijk"), "{items:?}");
    // And its own copy coming back does not replace the file.
    round(&mut a, 200, &[first]);
    assert_eq!(ids(&mut a, fav), [downloaded.id]);
}
