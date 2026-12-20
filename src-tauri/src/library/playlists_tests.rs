use super::*;
use crate::db::Db;
use crate::model::TrackRef;

fn track(id: &str) -> Track {
    Track {
        id: format!("ytmusic:{id}"),
        source: TrackRef::Stream {
            video_id: id.to_owned(),
        },
        title: id.to_owned(),
        artists: vec![],
        album: None,
        duration_ms: None,
        cover_url: Some("https://x.test/c".to_owned()),
        cover_key: None,
    }
}

#[tokio::test]
async fn favorites_stay_first_and_lists_can_be_edited() {
    let path = std::env::temp_dir().join(format!("meis-lists-{}.db", std::process::id()));
    let db = Db::open(&path).expect("db");
    db.call(|c| {
        import(c, "VL1", "Alfa", &[track("a"), track("b"), track("a")])?;
        import(c, "VL1", "Alfa", &[track("b")])?;
        let lists = list(c, Path::new(""))?;
        assert!(lists[0].favorites && lists.len() == 2);
        assert_eq!(lists[1].tracks, 1);

        let id = create(c, " Mía ")?;
        add(c, id, vec![track("a"), track("b"), track("a")])?;
        move_track(c, id, 1, 0)?;
        assert_eq!(tracks(c, id)?[0].title, "b");
        remove(c, id, "ytmusic:b")?;
        assert_eq!(tracks(c, id)?.len(), 1);

        assert!(toggle_favorite(c, track("a"))?);
        assert!(!toggle_favorite(c, track("a"))?);
        let favorites = favorites_id(c)?;
        delete(c, favorites)?;
        delete(c, id)?;
        assert_eq!(list(c, Path::new(""))?.len(), 2);
        assert!(create(c, "  ").is_err());
        Ok(())
    })
    .await
    .expect("playlists");
}
