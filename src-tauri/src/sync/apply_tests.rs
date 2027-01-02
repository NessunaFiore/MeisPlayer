use crate::library::playlists;
use crate::sync::local::tests::{database, round};
use crate::sync::local::FAVORITES;
use crate::sync::stamp::Stamp;
use crate::sync::state::tests::song;

#[test]
fn newer_song_details_arrive_without_losing_the_cover() {
    let mut db = database();
    let fav = playlists::favorites_id(&mut db).expect("favorites");
    let mut mine = song("one");
    mine.cover_url = Some("https://img/mine".to_owned());
    playlists::add(&mut db, fav, vec![mine]).expect("add");
    let mut theirs = round(&mut db, 10, &[]).upload;
    let list = theirs.lists.get_mut(FAVORITES).expect("favorites");
    let mut better = song("one");
    better.title = "Corrected".to_owned();
    let item = list.items.get_mut("ytmusic:one").expect("item");
    item.stamp.touch("phone", 50);
    item.track = Some(better);
    list.items.insert(
        "ytmusic:two".to_owned(),
        crate::sync::state::Item {
            stamp: Stamp::new("phone", 50),
            removed: false,
            track: Some(song("two")),
        },
    );
    round(&mut db, 60, &[theirs]);
    let first = playlists::tracks(&mut db, fav).expect("tracks").remove(0);
    assert_eq!(first.title, "Corrected");
    assert_eq!(first.cover_url.as_deref(), Some("https://img/mine"));
}

#[test]
fn the_newest_details_win_whichever_list_is_written_last() {
    let mut db = database();
    let mut theirs = round(&mut db, 10, &[]).upload;
    let list = |at: i64, title: &str| {
        let mut track = song("one");
        track.title = title.to_owned();
        let item = crate::sync::state::Item {
            stamp: Stamp::new("phone", at),
            removed: false,
            track: Some(track),
        };
        crate::sync::state::List {
            name: title.to_owned(),
            items: [("ytmusic:one".to_owned(), item)].into(),
            order: vec!["ytmusic:one".to_owned()],
            ..Default::default()
        }
    };
    theirs.lists.insert("a".to_owned(), list(90, "New"));
    theirs.lists.insert("b".to_owned(), list(20, "Old"));
    round(&mut db, 100, &[theirs]);
    let title: String = db
        .query_row(
            "SELECT json_extract(track, '$.title') FROM saved_tracks",
            [],
            |r| r.get(0),
        )
        .expect("title");
    assert_eq!(title, "New");
}
