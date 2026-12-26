//! Conexión con el servidor de salas.

use base64::Engine;
use futures_util::{SinkExt, StreamExt};
use reqwest::header::{CONNECTION, SEC_WEBSOCKET_KEY, SEC_WEBSOCKET_VERSION, UPGRADE};
use reqwest::StatusCode;
use serde::Deserialize;
use tokio_tungstenite::tungstenite::protocol::{Role, WebSocketConfig};
use tokio_tungstenite::tungstenite::Message;
use tokio_tungstenite::WebSocketStream;

use crate::error::{AppError, AppResult};

const SERVER: &str = "https://meisplayer-party.raiversawada.workers.dev";
/// Una cola llena ocupa unos 200 KB.
const BIGGEST: usize = 1 << 20;

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Created {
    pub code: String,
    pub host_key: String,
}

pub enum Heard {
    Text(String),
    /// El servidor cerró con este código: no hay que volver.
    Over(u16),
    Lost,
}

pub struct Socket(WebSocketStream<reqwest::Upgraded>);

/// Las salas usan HTTP/1.1: la conexión cambia de protocolo.
pub fn client() -> AppResult<reqwest::Client> {
    Ok(reqwest::Client::builder()
        .http1_only()
        .connect_timeout(std::time::Duration::from_secs(10))
        .build()?)
}

pub async fn create(http: &reqwest::Client) -> AppResult<Created> {
    let answer = http.post(format!("{SERVER}/rooms")).send().await?;
    Ok(answer.error_for_status()?.json().await?)
}

impl Socket {
    /// `NotFound` si la sala ya no existe.
    pub async fn open(http: &reqwest::Client, code: &str) -> AppResult<Self> {
        let key = base64::engine::general_purpose::STANDARD
            .encode(std::array::from_fn::<u8, 16, _>(|_| fastrand::u8(..)));
        let answer = http
            .get(format!("{SERVER}/rooms/{code}"))
            .header(CONNECTION, "Upgrade")
            .header(UPGRADE, "websocket")
            .header(SEC_WEBSOCKET_VERSION, "13")
            .header(SEC_WEBSOCKET_KEY, key)
            .send()
            .await?;
        match answer.status() {
            StatusCode::SWITCHING_PROTOCOLS => {}
            StatusCode::NOT_FOUND => return Err(AppError::NotFound),
            status => return Err(AppError::Network(status.to_string())),
        }
        let config = WebSocketConfig::default()
            .max_message_size(Some(BIGGEST))
            .max_frame_size(Some(BIGGEST));
        let stream = answer.upgrade().await?;
        Ok(Self(
            WebSocketStream::from_raw_socket(stream, Role::Client, Some(config)).await,
        ))
    }

    pub async fn say(&mut self, text: String) -> AppResult<()> {
        self.0
            .send(Message::text(text))
            .await
            .map_err(|e| AppError::Network(e.to_string()))
    }

    pub async fn hear(&mut self) -> Heard {
        loop {
            match self.0.next().await {
                Some(Ok(Message::Text(text))) => return Heard::Text(text.to_string()),
                Some(Ok(Message::Close(Some(frame)))) if u16::from(frame.code) >= 4000 => {
                    return Heard::Over(frame.code.into())
                }
                Some(Ok(Message::Close(_)) | Err(_)) | None => return Heard::Lost,
                Some(Ok(_)) => {}
            }
        }
    }
}
