use super::*;
use crate::library::playlists;
use crate::model::{QueueItem, RepeatMode, Track};
use crate::player::{Controller, PlayQueue, Saved};
use crate::sync::round::Round;
use crate::sync::state::tests::song;
use crate::sync::state::Shared;
use crate::sync::testing::{database, group, stand_in, Mailbox};

fn now(session: &Session, resume: Option<Vec<Track>>) -> Now {
    Now {
        device: session.short().to_owned(),
        name: session.short().to_owned(),
        playing: resume.is_some(),
        resume: resume.map(|t| (t, 61_000)),
        at: now_ms(),
    }
}

async fn turn(
    db: &Db,
    client: &Client,
    session: &Session,
    resume: Option<Vec<Track>>,
) -> AppResult<Round> {
    round(db, client, session, &now(session, resume), false).await
}

#[tokio::test]
async fn two_computers_meet_through_the_server() {
    let (client, mailbox) = stand_in().await;
    two_computers(&client).await;
    assert!(mailbox.copies().is_empty(), "leaving removes the copies");
}

/// Needs `npm run dev` in `party-server`.
#[tokio::test]
#[ignore = "needs a local sync server"]
async fn two_computers_through_a_real_server() {
    two_computers(&Client::new(reqwest::Client::new())).await;
}

async fn two_computers(client: &Client) {
    let (mut one, mut two) = (group("one"), group("two"));
    one.create().expect("create");
    two.join(&one.link().expect("link")).expect("join");
    let (one, two) = (one.session().expect("one"), two.session().expect("two"));
    let (a, b) = (database("a"), database("b"));
    a.call(|c| {
        let id = playlists::create(c, "Road")?;
        playlists::add(c, id, vec![song("one")])?;
        crate::history::record(c, &song("one"))
    })
    .await
    .expect("seed");

    let queue = Some(vec![song("one"), song("two")]);
    turn(&a, client, &one, queue).await.expect("first");
    // The first computer is off from here on.
    let done = turn(&b, client, &two, None).await.expect("second");
    assert!(done.outcome.changed);
    let (_, resume) = b.call(offer).await.expect("offer").expect("shown");
    assert_eq!((resume.tracks.len(), resume.position_ms), (2, 61_000));
    let lists = b
        .call(|c| playlists::list(c, std::path::Path::new(".")))
        .await
        .expect("lists");
    assert!(lists.iter().any(|l| l.name == "Road" && l.tracks == 1));
    assert_eq!(b.call(crate::history::count).await.expect("count"), 1);

    for session in [&one, &two] {
        let at = now_ms();
        client
            .delete(&session.keys, &session.device, at)
            .await
            .expect("delete");
    }
}

async fn joined() -> (Client, Mailbox, [(Db, Session); 2]) {
    let (client, mailbox, both, _) = joined_by().await;
    (client, mailbox, both)
}

async fn joined_by() -> (Client, Mailbox, [(Db, Session); 2], String) {
    let (client, mailbox) = stand_in().await;
    let (mut one, mut two) = (group("a"), group("b"));
    one.create().expect("create");
    let link = one.link().expect("link");
    two.join(&link).expect("join");
    let both = [
        (database("a"), one.session().expect("one")),
        (database("b"), two.session().expect("two")),
    ];
    for (db, session) in &both {
        turn(db, &client, session, None).await.expect("join");
    }
    (client, mailbox, both, link)
}

#[tokio::test]
async fn a_sync_is_one_request_and_an_unchanged_copy_does_not_travel() {
    let (client, mailbox, [(a, one), (b, two)]) = joined().await;
    // Joining: look first, then leave a copy.
    assert_eq!(mailbox.taken(), (4, 2));
    // What the other brought goes back once, with a sync that happens anyway.
    for uploads in [0, 1] {
        turn(&a, &client, &one, None).await.expect("settle");
        assert_eq!(mailbox.taken(), (1, uploads));
    }
    for _ in 0..3 {
        turn(&a, &client, &one, None).await.expect("quiet");
        assert_eq!(mailbox.taken(), (1, 0), "nothing of its own to leave");
    }
    a.call(|c| playlists::create(c, "New").map(|_| ()))
        .await
        .expect("create");
    turn(&a, &client, &one, None).await.expect("change");
    assert_eq!(mailbox.taken(), (1, 1));
    let done = turn(&b, &client, &two, None).await.expect("bring");
    assert!(done.outcome.changed);
    assert_eq!(mailbox.taken().0, 1);
    let pending = unsent(&b, &now(&two, None)).await.expect("unsent");
    assert!(!pending, "what arrived is no reason for another request");
}

#[tokio::test]
async fn what_a_device_brought_survives_when_it_leaves() {
    let (client, _, [(a, one), (b, two)], link) = joined_by().await;
    b.call(|c| playlists::create(c, "Trip").map(|_| ()))
        .await
        .expect("create");
    turn(&b, &client, &two, None).await.expect("leave a copy");
    turn(&a, &client, &one, None).await.expect("bring");
    client
        .delete(&two.keys, &two.device, now_ms())
        .await
        .expect("leave");
    turn(&a, &client, &one, None).await.expect("notice");
    turn(&a, &client, &one, None).await.expect("leave it again");
    let c = database("c");
    let mut third = group("c");
    third.join(&link).expect("join");
    let third = third.session().expect("session");
    turn(&c, &client, &third, None).await.expect("join");
    let lists = c
        .call(|c| playlists::list(c, std::path::Path::new(".")))
        .await
        .expect("lists");
    assert!(lists.iter().any(|l| l.name == "Trip"));
}

#[tokio::test]
async fn a_copy_the_server_lost_is_left_again() {
    let (client, mailbox, [(a, one), _]) = joined().await;
    turn(&a, &client, &one, None).await.expect("settle");
    mailbox.expire();
    turn(&a, &client, &one, None).await.expect("again");
    assert_eq!(mailbox.copies().len(), 1);
}

#[tokio::test]
async fn a_busy_server_is_left_alone() {
    let (client, mailbox, [(a, one), _]) = joined().await;
    mailbox.taken();
    mailbox.refuse(true);
    for _ in 0..5 {
        assert!(turn(&a, &client, &one, None).await.is_err());
    }
    assert_eq!(mailbox.taken().0, 1, "asked once, then rested");
}

#[tokio::test]
async fn a_removed_phone_cannot_read_what_comes_next() {
    let (client, mailbox, [(_, one), (b, two)]) = joined().await;
    let notice = Shared {
        moved: [("staying".to_owned(), "box".to_owned())].into(),
        ..Shared::default()
    };
    let none = BTreeMap::new();
    let copy = one.seal(&notice).expect("seal");
    client
        .exchange(&one.keys, &one.device, &none, Some(copy), now_ms())
        .await
        .expect("notice");
    let done = turn(&b, &client, &two, None).await.expect("read");
    assert_eq!(done.moved, Some(notice.moved));
    assert!(!mailbox.copies().is_empty());
}

#[test]
fn a_song_restored_at_startup_is_not_something_just_heard() {
    let item = QueueItem {
        item_id: "q1".to_owned(),
        track: song("one"),
    };
    let mut controller = Controller::new(PlayQueue::new(fastrand::Rng::with_seed(1)));
    let saved = Saved::imported(
        vec![item],
        Some("q1".to_owned()),
        5_000,
        false,
        RepeatMode::Off,
        1.0,
    );
    saved.apply(&mut controller);
    assert!(playing(&controller).is_none());
    controller.play();
    assert_eq!(
        playing(&controller).map(|(t, at)| (t.len(), at)),
        Some((1, 5_000))
    );
}

#[tokio::test]
async fn a_library_that_does_not_fit_still_receives() {
    let (client, mailbox, [(a, one), (b, two)]) = joined().await;
    a.call(|c| {
        let id = playlists::create(c, "Huge")?;
        // A copy travels compressed: repeated titles would fit.
        let title = || -> String { (0..400).map(|_| fastrand::alphanumeric()).collect() };
        let songs = (0..2_500).map(|_| song(&title()));
        playlists::add(c, id, songs.collect())
    })
    .await
    .expect("huge");
    b.call(|c| playlists::create(c, "Trip").map(|_| ()))
        .await
        .expect("create");
    turn(&b, &client, &two, None).await.expect("leave a copy");
    mailbox.taken();
    let done = turn(&a, &client, &one, None).await.expect("receive");
    assert!(done.too_big, "the user has to know");
    assert_eq!(mailbox.taken(), (1, 0));
    let lists = a
        .call(|c| playlists::list(c, std::path::Path::new(".")))
        .await
        .expect("lists");
    assert!(lists.iter().any(|l| l.name == "Trip"));
}
