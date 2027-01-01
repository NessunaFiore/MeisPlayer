//! Puente online para vinculación en redes distintas: ECDH P-256 + LinkCrypto E2E.

use std::collections::HashMap;
use std::sync::Arc;
use std::time::Duration;

use base64::Engine;
use futures_util::{SinkExt, StreamExt};
use reqwest::header::{CONNECTION, SEC_WEBSOCKET_KEY, SEC_WEBSOCKET_VERSION, UPGRADE};
use reqwest::StatusCode;
use serde::{Deserialize, Serialize};
use tokio::sync::mpsc;
use tokio::task::JoinHandle;
use tokio_tungstenite::tungstenite::protocol::{Role, WebSocketConfig};
use tokio_tungstenite::tungstenite::Message as WsMessage;
use tokio_tungstenite::WebSocketStream;

use super::crypto::{pair_channel_id, EcdhPair, Key};
use super::hub::Hub;
use super::protocol::PairRequest;
use crate::error::{AppError, AppResult};

const SERVER: &str = "https://meisplayer-party.raiversawada.workers.dev";
const MAX_FRAME: usize = 512 * 1024;
const PING_EVERY: Duration = Duration::from_secs(45);

#[derive(Deserialize)]
#[serde(tag = "t", rename_all = "camelCase")]
enum Incoming {
    Ecdh { r#pub: String },
    Pair { body: PairRequest },
    Hello { device: String, hello: String },
    Up { device: String, body: String },
    Bye { device: String },
}

#[derive(Serialize)]
#[serde(tag = "t", rename_all = "camelCase")]
enum Outgoing<'a> {
    Ecdh { r#pub: &'a str },
    Paired { body: &'a str },
    Down { device: &'a str, body: &'a str },
    Err { device: &'a str },
    PairErr,
}

async fn connect_ws(path: &str) -> AppResult<WebSocketStream<reqwest::Upgraded>> {
    let client = crate::net::client()
        .http1_only()
        .connect_timeout(Duration::from_secs(10))
        .build()?;
    let mut nonce = [0u8; 16];
    getrandom::fill(&mut nonce).map_err(|_| AppError::Internal("rng".into()))?;
    let key = base64::engine::general_purpose::STANDARD.encode(nonce);
    let url = format!("{SERVER}{path}");
    let response = client
        .get(&url)
        .header(CONNECTION, "Upgrade")
        .header(UPGRADE, "websocket")
        .header(SEC_WEBSOCKET_VERSION, "13")
        .header(SEC_WEBSOCKET_KEY, key)
        .send()
        .await?;
    if response.status() != StatusCode::SWITCHING_PROTOCOLS {
        return Err(AppError::Network("relay".into()));
    }
    let upgraded = response.upgrade().await?;
    let mut config = WebSocketConfig::default();
    config.max_message_size = Some(MAX_FRAME);
    config.max_frame_size = Some(MAX_FRAME);
    Ok(WebSocketStream::from_raw_socket(upgraded, Role::Client, Some(config)).await)
}

/// Canal temporal opaco (derivado del código) con intercambio ECDH P-256 efímero.
pub(super) async fn pair_channel(hub: Arc<Hub>, code: String) {
    let channel = pair_channel_id(&code);
    let path = format!("/link/pair-{channel}?role=pc");
    let Ok(mut ws) = connect_ws(&path).await else {
        return;
    };
    let mut shared: Option<Key> = None;
    let mut ping = tokio::time::interval(PING_EVERY);
    ping.tick().await;
    loop {
        tokio::select! {
            _ = ping.tick() => {
                if ws.send(WsMessage::Text("ping".into())).await.is_err() {
                    break;
                }
            }
            next = ws.next() => {
                let Some(Ok(msg)) = next else { break };
                let WsMessage::Text(text) = msg else { continue };
                let Ok(incoming) = serde_json::from_str::<Incoming>(&text) else { continue };
                match incoming {
                    Incoming::Ecdh { r#pub } => {
                        let Ok(pair) = EcdhPair::generate() else { break };
                        let my_pub = pair.public_b64();
                        let Ok(secret) = pair.agree(&r#pub) else { continue };
                        shared = Some(secret);
                        if let Ok(line) = serde_json::to_string(&Outgoing::Ecdh { r#pub: &my_pub }) {
                            let _ = ws.send(WsMessage::Text(line.into())).await;
                        }
                    }
                    Incoming::Pair { body } => {
                        let reply = match shared.as_ref() {
                            Some(secret) => match hub.pair_with_extra(&body, secret) {
                                Ok(sealed) => serde_json::to_string(&Outgoing::Paired { body: &sealed }),
                                Err(_) => serde_json::to_string(&Outgoing::PairErr),
                            },
                            None => serde_json::to_string(&Outgoing::PairErr),
                        };
                        if let Ok(line) = reply {
                            let _ = ws.send(WsMessage::Text(line.into())).await;
                        }
                        break;
                    }
                    _ => {}
                }
            }
        }
    }
}

/// Mantiene el puente online abierto mientras haya al menos un teléfono vinculado.
pub(super) async fn run(hub: Arc<Hub>) {
    let mut wait = Duration::from_secs(5);
    loop {
        if !hub.has_devices() {
            tokio::time::sleep(Duration::from_secs(3)).await;
            continue;
        }
        let pc_id = hub.pc_id();
        let path = format!("/link/pc-{pc_id}?role=pc");
        match connect_ws(&path).await {
            Ok(ws) => {
                wait = Duration::from_secs(5);
                serve_ws(&hub, ws).await;
            }
            Err(_) => {
                tokio::time::sleep(wait).await;
                wait = (wait * 2).min(Duration::from_secs(60));
            }
        }
    }
}

async fn serve_ws(hub: &Arc<Hub>, ws: WebSocketStream<reqwest::Upgraded>) {
    let (mut sink, mut stream) = ws.split();
    let (out_tx, mut out_rx) = mpsc::channel::<String>(64);
    let mut forwards: HashMap<String, JoinHandle<()>> = HashMap::new();
    let mut ping = tokio::time::interval(PING_EVERY);
    ping.tick().await;

    loop {
        tokio::select! {
            _ = ping.tick() => {
                if sink.send(WsMessage::Text("ping".into())).await.is_err() {
                    break;
                }
            }
            Some(line) = out_rx.recv() => {
                if sink.send(WsMessage::Text(line.into())).await.is_err() {
                    break;
                }
            }
            next = stream.next() => {
                let Some(Ok(msg)) = next else { break };
                let WsMessage::Text(text) = msg else { continue };
                let Ok(incoming) = serde_json::from_str::<Incoming>(&text) else { continue };
                match incoming {
                    Incoming::Hello { device, hello } => {
                        if let Some(old) = forwards.remove(&device) {
                            old.abort();
                        }
                        if let Ok(mut rx) = hub.connect(&device, &hello) {
                            let tx = out_tx.clone();
                            let dev = device.clone();
                            let task = tokio::spawn(async move {
                                while let Some(body) = rx.recv().await {
                                    let out = Outgoing::Down { device: &dev, body: &body };
                                    if let Ok(line) = serde_json::to_string(&out) {
                                        if tx.send(line).await.is_err() {
                                            break;
                                        }
                                    }
                                }
                            });
                            forwards.insert(device, task);
                        } else if let Ok(line) = serde_json::to_string(&Outgoing::Err { device: &device }) {
                            let _ = out_tx.send(line).await;
                        }
                    }
                    Incoming::Up { device, body } => {
                        // Se le dio por perdido y ha vuelto: que empiece una conexión nueva.
                        if hub.receive(&device, &body).is_err() && !hub.reaches(&device) {
                            if let Ok(line) = serde_json::to_string(&Outgoing::Err { device: &device }) {
                                let _ = sink.send(WsMessage::Text(line.into())).await;
                            }
                        }
                    }
                    // Al soltar su canal, `watch` retira solo esta conexión: la de Wi-Fi sigue.
                    Incoming::Bye { device } => {
                        if let Some(task) = forwards.remove(&device) {
                            task.abort();
                        }
                    }
                    Incoming::Ecdh { .. } | Incoming::Pair { .. } => {}
                }
            }
        }
    }
    for task in forwards.into_values() {
        task.abort();
    }
}
