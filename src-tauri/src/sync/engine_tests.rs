use super::*;
use crate::library::playlists;
use crate::model::{QueueItem, RepeatMode};
use crate::player::{PlayQueue, Saved};
use crate::sync::local::Outcome;
use crate::sync::state::tests::song;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};

fn database(name: &str) -> Db {
    let path = std::env::temp_dir().join(format!("meis-e2e-{name}-{}.db", now_ms()));
    Db::open(&path).expect("db")
}

fn group(name: &str) -> Group {
    let path = std::env::temp_dir().join(format!("meis-e2e-{name}-{}.bin", now_ms()));
    Group::open(path).expect("group")
}

async fn turn(
    db: &Db,
    client: &Client,
    session: &Session,
    resume: Option<Vec<Track>>,
) -> (Outcome, Vec<Shared>) {
    let now = Now {
        name: session.device.clone(),
        playing: resume.is_some(),
        resume: resume.map(|t| (t, 61_000)),
        at: now_ms(),
    };
    let (outcome, remotes, _) = round(db, client, session, &Copies::default(), now)
        .await
        .expect("round");
    let sealed = session.seal(&outcome.upload).expect("seal");
    client
        .put(&session.keys, &session.device, sealed)
        .await
        .expect("put");
    (outcome, remotes)
}

type Slots = Arc<Mutex<std::collections::BTreeMap<String, String>>>;

/// The slot API of `party-server`, in memory.
async fn stand_in() -> String {
    use axum::extract::{Path, State};
    use axum::routing::get;
    let list = get(|State(slots): State<Slots>| async move {
        let slots = lock(&slots);
        let names: Vec<_> = slots
            .keys()
            .map(|d| serde_json::json!({ "device": d, "rev": 0 }))
            .collect();
        serde_json::json!({ "slots": names }).to_string()
    });
    let one =
        get(
            |State(slots): State<Slots>, Path((_, device)): Path<(String, String)>| async move {
                lock(&slots).get(&device).cloned().unwrap_or_default()
            },
        )
        .put(
            |State(slots): State<Slots>,
             Path((_, device)): Path<(String, String)>,
             body: String| async move {
                lock(&slots).insert(device, body);
            },
        )
        .delete(
            |State(slots): State<Slots>, Path((_, device)): Path<(String, String)>| async move {
                lock(&slots).remove(&device);
            },
        );
    let app = axum::Router::new()
        .route("/vaults/{vault}/slots", list)
        .route("/vaults/{vault}/slots/{device}", one)
        .with_state(Slots::default());
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind");
    let address = listener.local_addr().expect("address");
    tokio::spawn(async move { axum::serve(listener, app).await });
    format!("http://{address}")
}

#[tokio::test]
async fn two_computers_meet_through_the_server() {
    let mut client = Client::new(reqwest::Client::new());
    client.base = stand_in().await;
    two_computers(client).await;
}

/// Needs `npm run dev` in `party-server`.
#[tokio::test]
#[ignore = "needs a local sync server"]
async fn two_computers_through_a_real_server() {
    two_computers(Client::new(reqwest::Client::new())).await;
}

async fn two_computers(client: Client) {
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

    turn(&a, &client, &one, Some(vec![song("one"), song("two")])).await;
    let (outcome, remotes) = turn(&b, &client, &two, None).await;
    assert!(outcome.changed);
    let resume = remotes[0].resume.as_ref().expect("resume");
    assert_eq!((resume.tracks.len(), resume.position_ms), (2, 61_000));
    let lists = b
        .call(|c| playlists::list(c, std::path::Path::new(".")))
        .await
        .expect("lists");
    assert!(lists.iter().any(|l| l.name == "Road" && l.tracks == 1));
    assert_eq!(b.call(crate::history::count).await.expect("count"), 1);

    client.delete(&one.keys, &one.device).await.expect("delete");
    client.delete(&two.keys, &two.device).await.expect("delete");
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

/// One other device whose copy cannot always be read.
async fn flaky(
    sealed: String,
    version: Arc<AtomicU64>,
    reads: Arc<AtomicU64>,
    down: Arc<AtomicBool>,
) -> String {
    use axum::http::StatusCode;
    use axum::routing::get;
    let list = get(move || async move {
        let rev = version.load(Ordering::SeqCst);
        serde_json::json!({ "slots": [{ "device": "other", "rev": rev }] }).to_string()
    });
    let one = get(move || async move {
        reads.fetch_add(1, Ordering::SeqCst);
        if down.load(Ordering::SeqCst) {
            return (StatusCode::INTERNAL_SERVER_ERROR, String::new());
        }
        (StatusCode::OK, sealed)
    });
    let app = axum::Router::new()
        .route("/vaults/{vault}/slots", list)
        .route("/vaults/{vault}/slots/{device}", one);
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind");
    let address = listener.local_addr().expect("address");
    tokio::spawn(async move { axum::serve(listener, app).await });
    format!("http://{address}")
}

#[tokio::test]
async fn an_unchanged_copy_is_not_downloaded_and_a_cached_one_covers_a_failure() {
    let mut group = group("flaky");
    group.create().expect("create");
    let session = group.session().expect("session");
    let shared = Shared {
        name: "other".to_owned(),
        ..Shared::default()
    };
    let sealed = crate::sync::pack::seal(&session.keys.cipher, "other", &shared).expect("seal");
    let (version, reads) = (Arc::new(AtomicU64::new(1)), Arc::new(AtomicU64::new(0)));
    let down = Arc::new(AtomicBool::new(false));
    let mut client = Client::new(reqwest::Client::new());
    client.base = flaky(sealed, version.clone(), reads.clone(), down.clone()).await;
    let (db, copies) = (database("flaky"), Copies::default());
    let look = || {
        let now = Now {
            name: "pc".to_owned(),
            resume: None,
            playing: false,
            at: now_ms(),
        };
        round(&db, &client, &session, &copies, now)
    };

    // Joining with a copy that cannot be read is refused.
    down.store(true, Ordering::SeqCst);
    assert!(look().await.is_err());
    down.store(false, Ordering::SeqCst);
    assert_eq!(look().await.expect("first").1.len(), 1);
    assert_eq!(look().await.expect("again").1.len(), 1);
    assert_eq!(
        reads.load(Ordering::SeqCst),
        2,
        "unchanged: not asked again"
    );
    version.store(2, Ordering::SeqCst);
    down.store(true, Ordering::SeqCst);
    let (_, remotes, partial) = look().await.expect("held");
    assert_eq!((remotes.len(), partial), (1, true));
}
