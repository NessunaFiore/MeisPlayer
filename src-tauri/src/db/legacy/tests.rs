use std::path::Path;

use rusqlite::Connection;

use crate::db::migrate;
use crate::library::{playlists, repo};

/// Imita el esquema de v5 con datos inventados.
fn old_library(path: &Path) {
    let old = Connection::open(path).expect("v5");
    old.execute_batch(
        r#"CREATE TABLE folders(path TEXT PRIMARY KEY);
        CREATE TABLE tracks(path TEXT PRIMARY KEY, folder TEXT NOT NULL DEFAULT '', title TEXT,
          artist TEXT, album TEXT, album_artist TEXT, track_no INTEGER, duration REAL,
          mtime REAL, cover_key TEXT);
        CREATE TABLE playlists(id INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE playlist_tracks(playlist_id INTEGER, pos INTEGER, path TEXT);
        CREATE TABLE kv(key TEXT PRIMARY KEY, value TEXT);
        INSERT INTO folders VALUES('C:\M');
        INSERT INTO tracks VALUES('C:\M\a.mp3','C:\M','Uno','Ana','Disco',NULL,1,12.5,100.7,'k');
        INSERT INTO tracks VALUES('C:\M\b.mp3','C:\M','Dos','Ana','Disco',NULL,2,20,101,'k');
        INSERT INTO playlists VALUES(1,'Vieja');
        INSERT INTO playlist_tracks VALUES(1,0,'C:\M\b.mp3');
        INSERT INTO kv VALUES('volume','40'),('shuffle','true'),('repeat_mode','"all"'),
          ('last_track_path','"C:\\M\\b.mp3"'),('last_position_ms','7000'),
          ('last_queue_paths','["C:\\M\\a.mp3","C:\\M\\b.mp3"]');"#,
    )
    .expect("fixture");
}

#[test]
fn imports_once_without_touching_the_source() {
    let dir = std::env::temp_dir().join(format!("meis-legacy-{}", std::process::id()));
    std::fs::create_dir_all(&dir).expect("dir");
    old_library(&dir.join("library.db"));
    std::fs::write(
        dir.join("playlists.json"),
        r#"[{"name":"Favoritos","system_kind":"favorites",
             "tracks":[{"path":"C:\\M\\a.mp3","title":"Uno"},{"ytmusic_id":"v1","title":"Red"}]}]"#,
    )
    .expect("json");
    let before = std::fs::read(dir.join("library.db")).expect("bytes");

    let mut new = Connection::open_in_memory().expect("v6");
    migrate(&mut new).expect("schema");
    let scratch = dir.join("scratch");
    super::run(&mut new, &dir, &scratch).expect("import");
    super::run(&mut new, &dir, &scratch).expect("segunda vez");

    let tracks = repo::all(&mut new).expect("tracks");
    assert_eq!(tracks.len(), 2);
    assert_eq!((tracks[0].duration_ms, tracks[0].mtime), (12_500, 100));
    assert_eq!(repo::folders(&mut new).expect("folders"), [r"C:\M"]);
    let lists = playlists::list(&mut new, &dir).expect("lists");
    let summary: Vec<(&str, u32)> = lists.iter().map(|l| (l.name.as_str(), l.tracks)).collect();
    assert_eq!(summary, [("Favoritos", 2), ("Vieja", 1)]);

    let saved = crate::player::load(&mut new).expect("load").expect("queue");
    let value = serde_json::to_value(saved).expect("json");
    assert_eq!(value["current"], "q2");
    assert_eq!(value["position_ms"], 7000);
    assert_eq!(value["repeat"], "all");
    assert_eq!(value["items"].as_array().map(Vec::len), Some(2));

    assert_eq!(
        std::fs::read(dir.join("library.db")).expect("bytes"),
        before
    );
    std::fs::remove_dir_all(dir).expect("clean");
}
