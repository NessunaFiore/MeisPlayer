//! Ordinary use in a random order: in the end every device has the same, and nothing is missing.

use std::collections::{BTreeMap, BTreeSet};

use rusqlite::Connection;

use super::local::tests::database;
use super::local::{exchange, fingerprint, load, prepare, save, set_aside, Now};
use super::state::tests::song;
use super::state::Shared;
use crate::library::playlists;

const NAMES: [&str; 3] = ["Rock", "Gym", "Road"];

struct Device {
    db: Connection,
    name: String,
    out: bool,
    peers: BTreeSet<String>,
}

type Lists = Vec<(u32, String, Vec<String>)>;

impl Device {
    fn lists(&mut self) -> Lists {
        let all = playlists::list(&mut self.db, std::path::Path::new(".")).expect("lists");
        let own = all.into_iter().filter(|l| !l.favorites);
        let named: Vec<(u32, String)> = own.map(|l| (l.id, l.name)).collect();
        named
            .into_iter()
            .map(|(id, name)| {
                let tracks = playlists::tracks(&mut self.db, id).expect("tracks");
                (id, name, tracks.into_iter().map(|t| t.id).collect())
            })
            .collect()
    }

    fn view(&mut self) -> Vec<(String, Vec<String>)> {
        let sorted = self.lists().into_iter().map(|(_, name, mut songs)| {
            songs.sort();
            (name, songs)
        });
        let mut all: Vec<_> = sorted.collect();
        all.sort();
        all
    }
}

struct World {
    devices: Vec<Device>,
    mail: BTreeMap<String, Shared>,
    at: i64,
    added: BTreeSet<String>,
    removed: BTreeSet<String>,
    log: Vec<String>,
}

impl World {
    fn new(count: usize) -> Self {
        let device = |i| Device {
            db: database(),
            name: format!("d{i}"),
            out: false,
            peers: BTreeSet::new(),
        };
        let mut world = Self {
            devices: (0..count).map(device).collect(),
            mail: BTreeMap::new(),
            at: 0,
            added: BTreeSet::new(),
            removed: BTreeSet::new(),
            log: Vec::new(),
        };
        world.everyone(2);
        world
    }

    fn everyone(&mut self, times: usize) {
        for _ in 0..times {
            (0..self.devices.len()).for_each(|i| self.sync(i));
        }
    }

    fn leave_copy(&mut self, i: usize, now: &Now) {
        let device = &mut self.devices[i];
        let copy = prepare(&mut device.db, now).expect("prepare");
        let print = fingerprint(&copy).expect("print");
        let mut local = load(&device.db).expect("load");
        if local.sent != print {
            self.mail.insert(device.name.clone(), copy);
            local.sent = print;
            save(&device.db, &local).expect("save");
        }
    }

    /// What `round` does, without a server.
    fn sync(&mut self, i: usize) {
        self.at += 10;
        if self.devices[i].out {
            return;
        }
        let name = self.devices[i].name.clone();
        let now = Now {
            device: name.clone(),
            name: name.clone(),
            resume: None,
            playing: false,
            at: self.at,
        };
        if load(&self.devices[i].db).expect("load").active {
            self.leave_copy(i, &now);
        }
        let others = self.mail.iter().filter(|(from, _)| **from != name);
        let (from, copies): (BTreeSet<String>, Vec<Shared>) = others
            .map(|(from, copy)| (from.clone(), copy.clone()))
            .unzip();
        let device = &mut self.devices[i];
        exchange(&mut device.db, &copies, &now).expect("exchange");
        if !device.peers.is_subset(&from) {
            let mut local = load(&device.db).expect("load");
            local.unsend();
            save(&device.db, &local).expect("save");
        }
        device.peers = from;
        if !self.mail.contains_key(&name) {
            self.leave_copy(i, &now);
        }
    }

    fn act(&mut self, i: usize, [kind, a, b]: [usize; 3], calm: bool) {
        self.at += 10;
        // Deleting a list takes what others were adding to it: here they have all seen it.
        if calm && (19..=24).contains(&kind) {
            self.everyone(4);
        }
        let device = &mut self.devices[i];
        let all = device.lists();
        let pick = (!all.is_empty()).then(|| all[a % all.len()].clone());
        let name = NAMES[b % NAMES.len()];
        self.log.push(format!("{} {kind} {name}", device.name));
        match (kind, pick) {
            (0..=11, _) => {
                playlists::create(&mut device.db, name).expect("create");
            }
            (12..=18, Some((id, ..))) => {
                playlists::rename(&mut device.db, id, name).expect("rename");
            }
            (19..=24, Some((id, _, songs))) => {
                playlists::delete(&mut device.db, id).expect("delete");
                self.removed.extend(songs);
                if calm {
                    self.everyone(4);
                }
            }
            (25..=46, Some((id, ..))) => {
                let new = song(&format!("s{}", self.added.len()));
                self.added.insert(new.id.clone());
                playlists::add(&mut device.db, id, vec![new]).expect("add");
            }
            (47..=52, Some((id, _, songs))) if !songs.is_empty() => {
                let gone = &songs[b % songs.len()];
                playlists::remove(&mut device.db, id, gone).expect("remove");
                self.removed.insert(gone.clone());
            }
            (53..=93, _) => self.sync(i),
            (94..=96, _) if !calm && !device.out => {
                set_aside(&mut device.db).expect("leave");
                device.out = true;
                device.peers.clear();
                self.mail.remove(&device.name);
            }
            (97.., _) => {
                device.out = false;
                self.sync(i);
            }
            _ => {}
        }
    }
}

fn run(seed: u64, count: usize, calm: bool) {
    let mut x = seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) | 1;
    let mut random = move |below: usize| {
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        (x >> 16) as usize % below
    };
    let mut world = World::new(count);
    for _ in 0..8 + seed % 40 {
        let (i, action) = (random(count), [random(100), random(1000), random(1000)]);
        world.act(i, action, calm);
    }
    world.devices.iter_mut().for_each(|d| d.out = false);
    world.everyone(4);
    let views: Vec<_> = world.devices.iter_mut().map(Device::view).collect();
    for view in &views {
        assert_eq!(*view, views[0], "seed {seed} of {count}: {:?}", world.log);
    }
    if calm {
        let here: BTreeSet<String> = views[0].iter().flat_map(|l| l.1.clone()).collect();
        let kept = world.added.difference(&world.removed);
        let lost: Vec<_> = kept.filter(|id| !here.contains(*id)).collect();
        assert!(
            lost.is_empty(),
            "seed {seed} of {count}: {lost:?} {:?}",
            world.log
        );
    }
}

fn seeds() -> u64 {
    let more = std::env::var("MEIS_SEEDS").ok();
    more.and_then(|n| n.parse().ok()).unwrap_or(40)
}

#[test]
fn every_device_ends_up_with_the_same() {
    (0..seeds()).for_each(|seed| run(seed, 2 + (seed % 2) as usize, false));
}

#[test]
fn no_song_goes_missing() {
    (0..seeds()).for_each(|seed| run(seed, 2 + (seed % 2) as usize, true));
}
