//! The mailbox of `party-server`, in memory, counting what it is asked.

use std::collections::BTreeMap;
use std::sync::{Arc, Mutex};

use axum::extract::{Path, State};
use axum::http::{HeaderMap, StatusCode};
use axum::routing::post;
use serde_json::json;

use super::client::Client;
use super::engine::{lock, now_ms};
use super::group::Group;
use crate::db::Db;

pub fn database(name: &str) -> Db {
    let unique = fastrand::u64(..);
    let path = std::env::temp_dir().join(format!("meis-e2e-{name}-{unique}.db"));
    Db::open(&path).expect("db")
}

pub fn group(name: &str) -> Group {
    let unique = fastrand::u64(..);
    let path = std::env::temp_dir().join(format!("meis-e2e-{name}-{unique}.bin"));
    Group::open(path).expect("group")
}

#[derive(Default)]
struct Inside {
    copies: BTreeMap<String, (u64, String)>,
    requests: u32,
    uploads: u32,
    refusing: bool,
}

#[derive(Clone, Default)]
pub struct Mailbox(Arc<Mutex<Inside>>);

impl Mailbox {
    pub fn copies(&self) -> Vec<String> {
        lock(&self.0).copies.keys().cloned().collect()
    }

    /// Requests and uploads since the last time.
    pub fn taken(&self) -> (u32, u32) {
        let mut inside = lock(&self.0);
        let counted = (inside.requests, inside.uploads);
        (inside.requests, inside.uploads) = (0, 0);
        counted
    }

    pub fn expire(&self) {
        lock(&self.0).copies.clear();
    }

    pub fn refuse(&self, on: bool) {
        lock(&self.0).refusing = on;
    }
}

async fn exchange(
    State(mailbox): State<Mailbox>,
    Path((_, device)): Path<(String, String)>,
    headers: HeaderMap,
    body: String,
) -> (StatusCode, String) {
    let mut inside = lock(&mailbox.0);
    inside.requests += 1;
    if inside.refusing {
        return (StatusCode::SERVICE_UNAVAILABLE, "busy".to_owned());
    }
    if !body.is_empty() {
        inside.uploads += 1;
        let last = inside.copies.get(&device).map_or(0, |c| c.0);
        let rev = (last + 1).max(now_ms().unsigned_abs());
        inside.copies.insert(device.clone(), (rev, body));
    }
    let seen = headers.get("X-Seen").and_then(|v| v.to_str().ok());
    let seen: Vec<&str> = seen.unwrap_or_default().split(',').collect();
    let others = inside.copies.iter().filter(|(id, _)| **id != device);
    let slots: Vec<_> = others
        .map(|(id, (rev, data))| {
            if seen.contains(&format!("{id}:{rev}").as_str()) {
                json!({ "device": id, "rev": rev })
            } else {
                json!({ "device": id, "rev": rev, "data": data })
            }
        })
        .collect();
    let mine = inside.copies.get(&device).map_or(0, |c| c.0);
    let reply = json!({ "mine": mine, "slots": slots });
    (StatusCode::OK, reply.to_string())
}

async fn close(
    State(mailbox): State<Mailbox>,
    Path((_, device)): Path<(String, String)>,
    body: String,
) -> StatusCode {
    let mut inside = lock(&mailbox.0);
    if inside.refusing {
        return StatusCode::SERVICE_UNAVAILABLE;
    }
    inside.copies.clear();
    inside
        .copies
        .insert(device, (now_ms().unsigned_abs(), body));
    StatusCode::NO_CONTENT
}

async fn remove(State(mailbox): State<Mailbox>, Path((_, device)): Path<(String, String)>) {
    lock(&mailbox.0).copies.remove(&device);
}

pub async fn stand_in() -> (Client, Mailbox) {
    let mailbox = Mailbox::default();
    let app = axum::Router::new()
        .route(
            "/vaults/{vault}/slots/{device}",
            post(exchange).delete(remove).put(close),
        )
        .with_state(mailbox.clone());
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind");
    let address = listener.local_addr().expect("address");
    tokio::spawn(async move { axum::serve(listener, app).await });
    let mut client = Client::new(reqwest::Client::new());
    client.base = format!("http://{address}");
    (client, mailbox)
}
