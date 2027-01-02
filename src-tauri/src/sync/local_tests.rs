use super::*;
use crate::library::playlists;
use crate::sync::state::tests::song;

pub fn database() -> Connection {
    let mut connection = Connection::open_in_memory().expect("memory");
    crate::db::migrate(&mut connection).expect("migrate");
    connection
}

pub fn now_on(device: &str, at: i64) -> Now {
    Now {
        device: device.to_owned(),
        name: device.to_owned(),
        resume: None,
        playing: false,
        at,
    }
}

pub fn round(db: &mut Connection, at: i64, remotes: &[Shared]) -> Outcome {
    // Each test database stays in one place, which makes a handy id.
    let device = format!("{:p}", std::ptr::from_ref(db));
    exchange(db, remotes, &now_on(&device, at)).expect("exchange")
}

fn favorites(db: &mut Connection) -> Vec<String> {
    let id = playlists::favorites_id(db).expect("favorites");
    playlists::tracks(db, id)
        .expect("tracks")
        .into_iter()
        .map(|t| t.title.clone())
        .collect()
}

fn named(db: &mut Connection) -> Vec<String> {
    let all = playlists::list(db, std::path::Path::new(".")).expect("list");
    all.into_iter()
        .filter(|l| !l.favorites)
        .map(|l| format!("{}:{}", l.name, l.tracks))
        .collect()
}

#[test]
fn two_computers_join_their_lists_and_removals_travel() {
    let (mut a, mut b) = (database(), database());
    let fav_a = playlists::favorites_id(&mut a).expect("id");
    playlists::add(&mut a, fav_a, vec![song("one")]).expect("add");
    let mix = playlists::create(&mut a, "Mix").expect("create");
    playlists::add(&mut a, mix, vec![song("two")]).expect("add");
    let fav_b = playlists::favorites_id(&mut b).expect("id");
    playlists::add(&mut b, fav_b, vec![song("three")]).expect("add");

    let from_a = round(&mut a, 100, &[]).upload;
    let from_b = round(&mut b, 200, &[from_a]).upload;
    assert!(round(&mut a, 300, &[from_b]).changed);
    assert_eq!((favorites(&mut a).len(), favorites(&mut b).len()), (2, 2));
    assert_eq!(named(&mut b), ["Mix:1"]);

    playlists::remove(&mut b, fav_b, "ytmusic:one").expect("remove");
    let removed = round(&mut b, 400, &[]).upload;
    round(&mut a, 500, std::slice::from_ref(&removed));
    assert_eq!(favorites(&mut a), ["three"]);

    playlists::delete(&mut a, mix).expect("delete");
    let deleted = round(&mut a, 600, &[]).upload;
    round(&mut b, 700, &[deleted]);
    assert!(named(&mut b).is_empty());
    // An old upload cannot bring anything back.
    round(&mut a, 800, &[removed]);
    assert!(named(&mut a).is_empty() && favorites(&mut a) == ["three"]);
}

#[test]
fn local_files_stay_where_they_are_and_are_not_uploaded() {
    let mut a = database();
    let mut local = song("file");
    local.id = "local:C:/music/file.mp3".to_owned();
    local.source = crate::model::TrackRef::Local {
        path: "C:/music/file.mp3".to_owned(),
    };
    let fav = playlists::favorites_id(&mut a).expect("id");
    playlists::add(&mut a, fav, vec![local, song("one")]).expect("add");
    let mut b = database();
    let other = playlists::favorites_id(&mut b).expect("id");
    playlists::add(&mut b, other, vec![song("two")]).expect("add");
    let from_b = round(&mut b, 100, &[]).upload;

    let up = round(&mut a, 200, &[from_b]).upload;
    assert!(!serde_json::to_string(&up)
        .expect("json")
        .contains("music/file"));
    // Which of the two songs goes first is arbitrary, but the same everywhere.
    assert_eq!(favorites(&mut a), ["file", "two", "one"]);
}

#[test]
fn history_is_not_duplicated_and_clearing_it_travels() {
    let (mut a, mut b) = (database(), database());
    crate::history::record(&mut a, &song("one")).expect("record");
    let from_a = round(&mut a, 100, &[]).upload;
    round(&mut b, 200, std::slice::from_ref(&from_a));
    let from_b = round(&mut b, 300, std::slice::from_ref(&from_a)).upload;
    round(&mut a, 400, &[from_b]);
    assert_eq!(crate::history::count(&mut a).expect("count"), 1);
    assert_eq!(crate::history::count(&mut b).expect("count"), 1);

    crate::history::clear(&mut b).expect("clear");
    forget_history(&mut b, i64::MAX / 2).expect("forget");
    let cleared = round(&mut b, 500, &[]).upload;
    round(&mut a, 600, &[cleared, from_a]);
    assert_eq!(crate::history::count(&mut a).expect("count"), 0);
}

#[test]
fn a_new_computer_takes_the_settings_of_the_group() {
    let patch = |theme: &str| {
        serde_json::from_value(serde_json::json!({ "theme": theme, "cacheLimitMb": 100 }))
            .expect("patch")
    };
    let (mut a, mut b) = (database(), database());
    crate::settings::patch(&mut a, patch("cafe")).expect("patch");
    let from_a = round(&mut a, 100, &[]).upload;
    assert!(
        !from_a.settings.contains_key("cacheLimitMb"),
        "device settings stay"
    );
    crate::settings::patch(&mut b, patch("rosa")).expect("patch");
    let first = round(&mut b, 200, std::slice::from_ref(&from_a));
    assert_eq!(
        first.settings,
        [("theme".to_owned(), serde_json::json!("cafe"))]
    );
    crate::settings::patch(&mut b, patch("light")).expect("patch");
    let changed = round(&mut b, 300, &[from_a]);
    assert_eq!(
        changed.upload.settings["theme"].value,
        serde_json::json!("light")
    );
}

#[test]
fn an_imported_list_can_be_deleted_and_imported_again() {
    let (mut a, mut b) = (database(), database());
    let import =
        |db: &mut Connection| playlists::import(db, "PL1", "Road", &[song("one")]).expect("import");
    let id_of = |db: &mut Connection| {
        let all = playlists::list(db, std::path::Path::new(".")).expect("list");
        all.into_iter().find(|l| !l.favorites).expect("imported").id
    };
    import(&mut a);
    let from_a = round(&mut a, 100, &[]).upload;
    round(&mut b, 150, &[from_a]);
    let id = id_of(&mut a);
    playlists::delete(&mut a, id).expect("delete");
    let deleted = round(&mut a, 200, &[]).upload;
    import(&mut a);
    let again = round(&mut a, 300, std::slice::from_ref(&deleted)).upload;
    assert_eq!(named(&mut a), ["Road:1"]);
    round(&mut b, 400, &[again]);
    assert_eq!(named(&mut b), ["Road:1"]);

    // A computer that joins with its own import keeps it.
    let mut c = database();
    import(&mut c);
    round(&mut c, 500, &[deleted]);
    assert_eq!(named(&mut c), ["Road:1"]);
}

#[test]
fn an_unknown_setting_value_is_not_pushed_back_over() {
    let mut b = database();
    crate::settings::patch(
        &mut b,
        serde_json::from_value(serde_json::json!({ "theme": "rosa" })).expect("patch"),
    )
    .expect("patch");
    round(&mut b, 100, &[]);
    let mut newer = Shared::default();
    let setting = crate::sync::state::Setting {
        stamp: crate::sync::stamp::Stamp::new("newer", 200),
        value: serde_json::json!("from-a-newer-version"),
    };
    newer.settings.insert("theme".to_owned(), setting);
    for at in [300, 400] {
        let next = round(&mut b, at, std::slice::from_ref(&newer));
        assert_eq!(
            next.upload.settings["theme"].value,
            serde_json::json!("from-a-newer-version")
        );
        assert!(next.settings.is_empty());
    }
}

#[test]
fn changing_a_synced_setting_back_right_away_sticks() {
    let patch =
        |theme: &str| serde_json::from_value(serde_json::json!({ "theme": theme })).expect("patch");
    let (mut a, mut b) = (database(), database());
    crate::settings::patch(&mut a, patch("cafe")).expect("patch");
    crate::settings::patch(&mut b, patch("rosa")).expect("patch");
    let from_a = round(&mut a, 100, &[]).upload;
    round(&mut b, 200, std::slice::from_ref(&from_a));
    assert_eq!(
        crate::settings::load(&mut b).expect("load").theme,
        crate::model::ThemeId::Cafe
    );
    crate::settings::patch(&mut b, patch("rosa")).expect("patch");
    let next = round(&mut b, 300, &[from_a]);
    assert_eq!(
        next.upload.settings["theme"].value,
        serde_json::json!("rosa")
    );
    assert_eq!(
        crate::settings::load(&mut b).expect("load").theme,
        crate::model::ThemeId::Rosa
    );
}

#[test]
fn a_cover_saved_through_another_list_survives_a_merge() {
    let (mut a, mut b) = (database(), database());
    let mut covered = song("one");
    covered.cover_key = Some("local-cover".to_owned());
    let mix = playlists::create(&mut b, "Mine").expect("create");
    playlists::add(&mut b, mix, vec![covered]).expect("add");
    let fav = playlists::favorites_id(&mut a).expect("id");
    playlists::add(&mut a, fav, vec![song("one")]).expect("add");
    let from_a = round(&mut a, 100, &[]).upload;
    round(&mut b, 200, &[from_a]);
    let kept = playlists::tracks(&mut b, mix).expect("tracks");
    assert_eq!(kept[0].cover_key.as_deref(), Some("local-cover"));
}

#[test]
fn history_and_skips_are_capped_even_alone() {
    let mut a = database();
    for n in 0..2_100i64 {
        let track = serde_json::to_string(&song(&format!("s{n}"))).expect("json");
        let id = format!("ytmusic:s{n}");
        a.execute(
            "INSERT INTO play_history(track_id, artist, track, played_at) VALUES(?1, '', ?2, ?3)",
            rusqlite::params![id, track, n + 1],
        )
        .expect("play");
        a.execute(
            "INSERT INTO skips(track_id, track, skipped_at) VALUES(?1, ?2, ?3)",
            rusqlite::params![id, track, n + 1],
        )
        .expect("skip");
    }
    let upload = round(&mut a, 100, &[]).upload;
    assert_eq!((upload.plays.len(), upload.skips.len()), (2_000, 500));
    let count = |db: &Connection, table: &str| {
        db.query_row(&format!("SELECT count(*) FROM {table}"), [], |r| {
            r.get::<_, u32>(0)
        })
        .expect("count")
    };
    assert_eq!(
        (count(&a, "play_history"), count(&a, "skips")),
        (2_000, 500)
    );
}

#[test]
fn a_local_song_does_not_lend_its_position_to_the_next_one() {
    let mut db = database();
    let mut file = song("file");
    file.source = crate::model::TrackRef::Local {
        path: "C:/music/file.mp3".to_owned(),
    };
    let now = Now {
        resume: Some((vec![file, song("next")], 90_000)),
        playing: true,
        ..now_on("pc", 100)
    };
    let upload = exchange(&mut db, &[], &now).expect("exchange").upload;
    assert!(upload.resume.is_none(), "{:?}", upload.resume);
}

#[test]
fn a_paused_player_that_never_published_does_not_claim_to_be_the_latest() {
    let mut db = database();
    let paused = |playing| Now {
        resume: Some((vec![song("one")], 5_000)),
        playing,
        ..now_on("pc", 100)
    };
    let upload = exchange(&mut db, &[], &paused(false))
        .expect("exchange")
        .upload;
    assert!(upload.resume.is_none());
    let upload = exchange(&mut db, &[], &paused(true))
        .expect("exchange")
        .upload;
    assert_eq!(upload.resume.map(|r| (r.at, r.since)), Some((100, 100)));
}
