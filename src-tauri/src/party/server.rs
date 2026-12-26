//! La página de los invitados y lo que pide.

use std::sync::Arc;

use axum::body::Body;
use axum::extract::{DefaultBodyLimit, Path, Query, State};
use axum::http::{header, StatusCode};
use axum::response::{Html, IntoResponse, Response};
use axum::routing::{get, post};
use axum::Router;
use serde::Deserialize;
use serde_json::{json, Value};
use tokio::net::TcpListener;

use super::host::Party;
use crate::error::AppResult;
use crate::model::{PlayerStatus, Track};
use crate::player::Refusal;

const PAGE: &str = include_str!("page.html");
const PORT: u16 = 47_820;
/// Canciones de la cola que ve cada invitado.
const SHOWN: usize = 100;
const RULES: &str = "default-src 'none'; img-src 'self' https: data:; connect-src 'self'; \
    style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; \
    frame-ancestors 'none'";

pub async fn bind() -> AppResult<TcpListener> {
    match TcpListener::bind(("0.0.0.0", PORT)).await {
        Ok(listener) => Ok(listener),
        Err(_) => Ok(TcpListener::bind(("0.0.0.0", 0)).await?),
    }
}

pub async fn serve(listener: TcpListener, party: Arc<Party>) {
    if let Err(error) = axum::serve(listener, router(party)).await {
        tracing::error!(%error, "la party se detuvo");
    }
}

fn router(party: Arc<Party>) -> Router {
    Router::new()
        .route("/p/{token}", get(page))
        .route("/p/{token}/state", get(state))
        .route("/p/{token}/search", get(search))
        .route("/p/{token}/cover/{id}", get(cover))
        .route("/p/{token}/add", post(add))
        .route("/p/{token}/move", post(reorder))
        .route("/p/{token}/remove", post(remove))
        .layer(DefaultBodyLimit::max(4096))
        .with_state(party)
}

type Host = State<Arc<Party>>;

const GONE: StatusCode = StatusCode::NOT_FOUND;

fn typed(kind: &'static str, body: impl Into<Body>) -> Response {
    let headers = [
        (header::CONTENT_TYPE, kind),
        (header::X_CONTENT_TYPE_OPTIONS, "nosniff"),
        (header::CACHE_CONTROL, "no-store"),
    ];
    (headers, body.into()).into_response()
}

fn data(value: &Value) -> Response {
    typed("application/json", value.to_string())
}

async fn page(State(party): Host, Path(token): Path<String>) -> Result<Response, StatusCode> {
    party.enter(&token, |_| ()).ok_or(GONE)?;
    let headers = [
        (header::CONTENT_SECURITY_POLICY, RULES),
        (header::REFERRER_POLICY, "no-referrer"),
        (header::CACHE_CONTROL, "no-store"),
    ];
    Ok((headers, Html(PAGE)).into_response())
}

/// Una portada de internet se abre directamente; la de la biblioteca la entrega este equipo.
fn picture(track: &Track, item_id: &str) -> Option<String> {
    match (&track.cover_url, &track.cover_key) {
        (Some(url), _) if url.starts_with("https://") => Some(url.clone()),
        (_, Some(_)) => Some(format!("/cover/{item_id}")),
        _ => None,
    }
}

fn song(track: &Track, id: &str, by: Option<&String>) -> Value {
    json!({
        "id": id,
        "title": track.title,
        "artist": track.artist_line(),
        "cover": picture(track, id),
        "by": by,
    })
}

#[derive(Deserialize)]
#[serde(default)]
struct Visit {
    guest: String,
    name: String,
    rev: i64,
}

impl Default for Visit {
    fn default() -> Self {
        Self {
            guest: String::new(),
            name: String::new(),
            rev: -1,
        }
    }
}

async fn state(
    State(party): Host,
    Path(token): Path<String>,
    Query(visit): Query<Visit>,
) -> Result<Response, StatusCode> {
    party.greet(&token, &visit.guest, &visit.name).ok_or(GONE)?;
    let by = party.enter(&token, |room| room.by.clone()).ok_or(GONE)?;
    let (now, version, queue) = party.player.read(|c| {
        let version = c.version();
        let queue = (i64::from(version) != visit.rev).then(|| c.snapshot());
        (c.state(), version, queue)
    });
    let queue = queue.map(|snapshot| {
        let waiting = snapshot.upcoming_ids.iter().take(SHOWN);
        waiting
            .filter_map(|id| snapshot.items.iter().find(|item| &item.item_id == id))
            .map(|item| song(&item.track, &item.item_id, by.get(&item.item_id)))
            .collect::<Vec<_>>()
    });
    Ok(data(&json!({
        "host": party.host_name(),
        "current": now.item.map(|i| song(&i.track, &i.item_id, by.get(&i.item_id))),
        "playing": now.status == PlayerStatus::Playing,
        "position": now.position_ms,
        "duration": now.duration_ms.unwrap_or(0),
        "rev": version,
        "queue": queue,
    })))
}

#[derive(Deserialize)]
struct Asked {
    q: String,
}

async fn search(
    State(party): Host,
    Path(token): Path<String>,
    Query(asked): Query<Asked>,
) -> Result<Response, StatusCode> {
    party.enter(&token, |_| ()).ok_or(GONE)?;
    let query: String = asked.q.trim().chars().take(100).collect();
    if query.is_empty() {
        return Ok(data(&json!([])));
    }
    let found = party.search(&query).await.map_err(|error| {
        tracing::warn!(%error, "falló la búsqueda de un invitado");
        StatusCode::BAD_GATEWAY
    })?;
    party
        .enter(&token, |room| room.remember(&found))
        .ok_or(GONE)?;
    let songs: Vec<Value> = found.iter().map(|t| song(t, &t.id, None)).collect();
    Ok(data(&json!(songs)))
}

/// Solo portadas de lo que hay en la cola.
async fn cover(
    State(party): Host,
    Path((token, id)): Path<(String, String)>,
) -> Result<Response, StatusCode> {
    party.enter(&token, |_| ()).ok_or(GONE)?;
    let key = party.player.read(|c| {
        let items = c.snapshot().items;
        let item = items.into_iter().find(|item| item.item_id == id)?;
        item.track.cover_key
    });
    let file = crate::library::covers::file(&party.covers, &key.ok_or(GONE)?);
    let image = tokio::fs::read(file).await.map_err(|_| GONE)?;
    Ok(typed("image/jpeg", image))
}

#[derive(Deserialize)]
struct Order {
    id: String,
    #[serde(default)]
    before: Option<String>,
    #[serde(default)]
    name: String,
}

fn order(body: &str) -> Result<Order, StatusCode> {
    serde_json::from_str(body).map_err(|_| StatusCode::BAD_REQUEST)
}

fn answer(result: Result<(), Refusal>) -> Response {
    let reason = match result {
        Ok(()) => return StatusCode::NO_CONTENT.into_response(),
        Err(Refusal::Duplicated) => "dup",
        Err(Refusal::Full) => "full",
        Err(Refusal::Shuffled) => "shuffle",
        Err(Refusal::Missing) => "missing",
    };
    (StatusCode::CONFLICT, reason).into_response()
}

async fn add(
    State(party): Host,
    Path(token): Path<String>,
    body: String,
) -> Result<Response, StatusCode> {
    let order = order(&body)?;
    let track = party
        .enter(&token, |room| room.found(&order.id))
        .ok_or(GONE)?;
    let result = track
        .ok_or(Refusal::Missing)
        .and_then(|track| party.add(&token, track, &order.name));
    Ok(answer(result))
}

async fn reorder(
    State(party): Host,
    Path(token): Path<String>,
    body: String,
) -> Result<Response, StatusCode> {
    party.enter(&token, |_| ()).ok_or(GONE)?;
    let order = order(&body)?;
    Ok(answer(
        party.move_before(&order.id, order.before.as_deref()),
    ))
}

async fn remove(
    State(party): Host,
    Path(token): Path<String>,
    body: String,
) -> Result<Response, StatusCode> {
    party.enter(&token, |_| ()).ok_or(GONE)?;
    Ok(answer(party.remove(&order(&body)?.id)))
}
