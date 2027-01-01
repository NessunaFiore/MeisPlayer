//! Puerta de entrada en la red local. Sin la clave solo se obtiene el nombre del equipo.

use std::convert::Infallible;
use std::sync::Arc;

use axum::body::Body;
use axum::extract::{Query, State};
use axum::http::StatusCode;
use axum::response::Response;
use axum::routing::{get, post};
use axum::Router;
use futures_util::stream;
use serde::Deserialize;
use tokio::net::TcpListener;

use super::hub::Hub;
use super::protocol::PairRequest;
use crate::error::{AppError, AppResult};

const PORT: u16 = 47_813 + crate::channel::PORT_SHIFT;

/// Si otro programa ocupa el puerto, prueba los siguientes que no usa el descubrimiento.
pub async fn bind() -> AppResult<TcpListener> {
    let mut last = None;
    for port in [PORT, PORT + 2, PORT + 3, PORT + 4, 0] {
        match TcpListener::bind(("0.0.0.0", port)).await {
            Ok(listener) => return Ok(listener),
            Err(error) => last = Some(error),
        }
    }
    Err(last.map_or(AppError::NotFound, AppError::Io))
}

pub async fn serve(listener: TcpListener, hub: Arc<Hub>) {
    let router = Router::new()
        .route("/meis/info", get(info))
        .route("/meis/pair", post(pair))
        .route("/meis/events", get(events))
        .route("/meis/send", post(send))
        .with_state(hub);
    if let Err(error) = axum::serve(listener, router).await {
        tracing::error!(%error, "la vinculación se detuvo");
    }
}

#[derive(Deserialize)]
struct From {
    device: String,
    #[serde(default)]
    hello: String,
}

fn refused(error: AppError) -> StatusCode {
    tracing::debug!(%error, "vinculación rechazada");
    StatusCode::UNAUTHORIZED
}

async fn info(State(hub): State<Arc<Hub>>) -> String {
    hub.info().to_string()
}

async fn pair(State(hub): State<Arc<Hub>>, body: String) -> Result<String, StatusCode> {
    let request: PairRequest = serde_json::from_str(&body).map_err(|_| StatusCode::BAD_REQUEST)?;
    hub.pair(&request).map_err(refused)
}

/// Respuesta que no termina: una línea por mensaje.
async fn events(
    State(hub): State<Arc<Hub>>,
    Query(from): Query<From>,
) -> Result<Response, StatusCode> {
    let lines = hub.connect(&from.device, &from.hello).map_err(refused)?;
    let body = stream::unfold(lines, |mut lines| async move {
        let line = lines.recv().await?;
        Some((Ok::<_, Infallible>(format!("{line}\n")), lines))
    });
    Ok(Response::new(Body::from_stream(body)))
}

async fn send(
    State(hub): State<Arc<Hub>>,
    Query(from): Query<From>,
    body: String,
) -> Result<StatusCode, StatusCode> {
    hub.receive(&from.device, &body).map_err(refused)?;
    Ok(StatusCode::NO_CONTENT)
}
