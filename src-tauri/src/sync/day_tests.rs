//! What a day of use costs the server, with the real rules, and the meeting with a real phone.

use super::client::Client;
use super::engine::now_ms;
use super::group::Session;
use super::local::{load, Now};
use super::round::{round, unsent};
use super::state::tests::song;
use super::testing::{database, group, stand_in, Mailbox};
use super::watch::{fingerprint, Watch, DAY};
use crate::db::Db;
use crate::library::playlists;

const SECOND: i64 = 1_000;
const MINUTE: i64 = 60 * SECOND;
const HOUR: i64 = 60 * MINUTE;

/// How someone uses one device in a day.
struct Habits {
    name: &'static str,
    /// Hours at which the app opens, and for how many it stays open.
    opens: &'static [i64],
    stays: i64,
    /// Minutes between pauses; each one lasts two minutes.
    pauses: i64,
    /// Minutes between changes to the lists.
    changes: i64,
    /// Minutes between looking at the window again.
    looks: i64,
}

struct Device {
    db: Db,
    session: Session,
    watch: Watch,
    made: u32,
}

impl Device {
    fn now(&self, at: i64, playing: bool, position: u32) -> Now {
        Now {
            device: self.session.short().to_owned(),
            name: self.session.short().to_owned(),
            resume: Some((vec![song("one"), song("two")], position)),
            playing,
            at,
        }
    }

    async fn sync(&mut self, client: &Client, now: &Now, asked: bool) {
        // Out of allowance is part of a day too.
        let _ = round(&self.db, client, &self.session, now, asked).await;
        let lists = self.db.call(fingerprint).await.expect("lists");
        self.watch.done(now.at, lists);
        self.watch.spent = self.db.call(|c| Ok(load(c)?.spent.1)).await.expect("spent");
    }

    async fn day(&mut self, client: &Client, habits: &Habits, start: i64) {
        for open in habits.opens {
            let (from, until) = (start + open * HOUR, start + (open + habits.stays) * HOUR);
            let mut position = 0;
            let first = self.now(from, false, position);
            self.sync(client, &first, false).await;
            let mut at = from;
            while at < until {
                at += 3 * SECOND;
                let minute = (at - from) / MINUTE;
                let on_the_minute = (at - from) % MINUTE < 3 * SECOND && minute > 0;
                let playing = minute % habits.pauses >= 2;
                position += if playing { 3_000 } else { 0 };
                if on_the_minute && minute % habits.changes == 0 {
                    self.made += 1;
                    let title = format!("{}{}", self.session.short(), self.made);
                    self.db
                        .call(move |c| {
                            let id = playlists::favorites_id(c)?;
                            playlists::add(c, id, vec![song(&title)])
                        })
                        .await
                        .expect("change");
                }
                let lists = self.db.call(fingerprint).await.expect("lists");
                let back = on_the_minute && minute % habits.looks == 0 && self.watch.opened(at);
                if self.watch.look(at, &lists, playing) || back {
                    let now = self.now(at, playing, position);
                    self.sync(client, &now, false).await;
                }
            }
            let last = self.now(until, false, position);
            if unsent(&self.db, &last).await.expect("unsent") {
                self.sync(client, &last, true).await;
            }
        }
    }
}

async fn pair(client: &Client) -> [Device; 2] {
    let (mut one, mut two) = (group("day-a"), group("day-b"));
    one.create().expect("create");
    two.join(&one.link().expect("link")).expect("join");
    let device = |name: &str, session| Device {
        db: database(name),
        session,
        watch: Watch::default(),
        made: 0,
    };
    let mut both = [
        device("day-a", one.session().expect("one")),
        device("day-b", two.session().expect("two")),
    ];
    for device in &mut both {
        let now = device.now(DAY, false, 0);
        device.sync(client, &now, false).await;
    }
    both
}

async fn measure(habits: &Habits) -> (u32, u32) {
    let (client, mailbox): (Client, Mailbox) = stand_in().await;
    let [mut one, mut two] = pair(&client).await;
    mailbox.taken();
    for device in [&mut one, &mut two] {
        device.day(&client, habits, 2 * DAY).await;
    }
    mailbox.taken()
}

const LIGHT: Habits = Habits {
    name: "ligero",
    opens: &[8, 20],
    stays: 1,
    pauses: 60,
    changes: 50,
    looks: 30,
};
const NORMAL: Habits = Habits {
    name: "normal",
    opens: &[8, 13, 20],
    stays: 2,
    pauses: 45,
    changes: 40,
    looks: 30,
};
const HEAVY: Habits = Habits {
    name: "intenso",
    opens: &[6, 15],
    stays: 7,
    pauses: 6,
    changes: 4,
    looks: 5,
};

#[tokio::test]
async fn a_light_day_costs_a_handful_of_requests() {
    let (requests, uploads) = measure(&LIGHT).await;
    assert!(requests <= 2 * 15, "{requests}");
    assert!(uploads <= requests);
}

/// `cargo test what_a_day_costs -- --ignored --nocapture`
#[tokio::test]
#[ignore = "prints the figures of the changes document"]
async fn what_a_day_costs() {
    let days = [&LIGHT, &NORMAL, &HEAVY].map(measure);
    let [light, normal, heavy] = days;
    let counted = tokio::join!(light, normal, heavy);
    for (habits, (requests, uploads)) in [LIGHT, NORMAL, HEAVY]
        .iter()
        .zip([counted.0, counted.1, counted.2])
    {
        println!(
            "DIA {} dos_equipos solicitudes={requests} escrituras={uploads}",
            habits.name
        );
    }
}

/// Leaves a group open for the Android test `aPhoneReadsWhatAComputerLeft`, in two steps:
/// `MEIS_MEETING=<file>` and, after the phone has been there, the same with `MEIS_BACK=1`.
#[tokio::test]
#[ignore = "needs a local sync server and the Android test"]
async fn a_computer_and_a_phone_meet() {
    let file = std::path::PathBuf::from(std::env::var("MEIS_MEETING").expect("file"));
    let client = Client::new(reqwest::Client::new());
    let mut own = group("meeting");
    let back = std::env::var("MEIS_BACK").is_ok();
    if back {
        let link = std::fs::read_to_string(&file).expect("link");
        own.join(link.trim()).expect("join");
    } else {
        own.create().expect("create");
        std::fs::write(&file, own.link().expect("link")).expect("write");
    }
    let session = own.session().expect("session");
    let db = database("meeting");
    if !back {
        db.call(|c| {
            let id = playlists::create(c, "Road")?;
            playlists::add(c, id, vec![song("abcdefghijk")])?;
            crate::history::record(c, &song("abcdefghijk"))
        })
        .await
        .expect("seed");
    }
    let now = Now {
        device: session.short().to_owned(),
        name: "PC".to_owned(),
        resume: None,
        playing: false,
        at: now_ms(),
    };
    round(&db, &client, &session, &now, true)
        .await
        .expect("round");
    if back {
        let favorites = db
            .call(|c| {
                let id = playlists::favorites_id(c)?;
                playlists::tracks(c, id)
            })
            .await
            .expect("favorites");
        let ids: Vec<&str> = favorites.iter().map(|t| t.id.as_str()).collect();
        assert_eq!(ids, ["ytmusic:fromphone01"]);
    }
}
