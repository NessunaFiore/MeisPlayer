//! Vía rápida: pide el audio a YouTube sin lanzar yt-dlp.
//!
//! Se abre la página de un vídeo como invitado y se reutilizan sus cookies y su `visitorData`
//! para las demás canciones. YouTube acepta o rechaza cada identidad entera, así que la que
//! funciona se conserva. Si esta vía falla, el llamador recurre a yt-dlp.

use std::sync::{Mutex, PoisonError};
use std::time::{Duration, Instant};

use futures_util::future::select_ok;
use reqwest::header::{COOKIE, ORIGIN, RANGE, SET_COOKIE, USER_AGENT};
use serde_json::{json, Value};

use super::player_response::{self, Answer};
use super::source::Upstream;
use crate::error::{AppError, AppResult};

const SITE: &str = "https://www.youtube.com";
const CLIENT_VERSION: &str = "1.02";
const PAGE_AGENT: &str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.7827.232 Safari/537.36";
const PLAYER_AGENT: &str = "Mozilla/5.0 (Macintosh; Intel Mac OS X 15_7_3) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15";
/// Pasado este tiempo sale más a cuenta yt-dlp.
const LIMIT: Duration = Duration::from_secs(8);
const ROUNDS: u32 = 2;
/// Descanso tras un bloqueo, para no sumar la espera a cada canción.
const PAUSE: Duration = Duration::from_secs(5 * 60);
const IDENTITY_LIFE: Duration = Duration::from_secs(12 * 3600);

#[derive(Clone)]
struct Identity {
    visitor: String,
    cookies: String,
    timestamp: Option<u64>,
    created: Instant,
}

#[derive(Default)]
struct State {
    identity: Option<Identity>,
    http: Option<reqwest::Client>,
    paused_until: Option<Instant>,
}

#[derive(Default)]
pub struct Direct {
    state: Mutex<State>,
}

impl Direct {
    fn state(&self) -> std::sync::MutexGuard<'_, State> {
        self.state.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn available(&self) -> bool {
        self.state()
            .paused_until
            .is_none_or(|until| Instant::now() >= until)
    }

    /// YouTube rechazó el audio: la próxima canción estrena identidad y conexión.
    pub fn drop_identity(&self) {
        let mut state = self.state();
        state.identity = None;
        state.http = None;
    }

    /// YouTube también marca la conexión: tras un bloqueo hay que estrenar otra, y por eso
    /// estas peticiones no comparten cliente con el resto de la aplicación.
    fn http(&self) -> AppResult<reqwest::Client> {
        let mut state = self.state();
        if let Some(http) = &state.http {
            return Ok(http.clone());
        }
        let http = reqwest::Client::builder()
            .http1_only()
            .connect_timeout(Duration::from_secs(5))
            .read_timeout(Duration::from_secs(6))
            .build()?;
        state.http = Some(http.clone());
        Ok(http)
    }

    pub async fn resolve(&self, video_id: &str) -> AppResult<Upstream> {
        let result = tokio::time::timeout(LIMIT, self.attempt(video_id))
            .await
            .unwrap_or_else(|_| Err(AppError::Network("la vía rápida no respondió".to_owned())));
        // Que un vídeo concreto no se pueda reproducir no dice nada de los demás.
        if matches!(result, Err(AppError::AuthRequired | AppError::Network(_))) {
            self.drop_identity();
            self.state().paused_until = Some(Instant::now() + PAUSE);
        }
        result
    }

    async fn attempt(&self, video_id: &str) -> AppResult<Upstream> {
        let known = self
            .state()
            .identity
            .clone()
            .filter(|i| i.created.elapsed() < IDENTITY_LIFE);
        if let Some(identity) = known {
            match player(&self.http()?, video_id, &identity).await {
                Ok(answer) => return Ok(upstream(answer)),
                Err(error @ AppError::SourceUnavailable) => return Err(error),
                Err(_) => self.drop_identity(),
            }
        }
        // Muchas identidades nuevas salen malas: se prueban de dos en dos y vale la primera buena.
        let mut failure = AppError::SourceUnavailable;
        for _ in 0..ROUNDS {
            let http = self.http()?;
            let racers = [0, 1].map(|_| Box::pin(fresh(&http, video_id)));
            match select_ok(racers).await {
                Ok(((identity, answer), _)) => {
                    self.state().identity = Some(identity);
                    return Ok(upstream(answer));
                }
                Err(error @ AppError::SourceUnavailable) => return Err(error),
                Err(error) => failure = error,
            }
            self.drop_identity();
        }
        Err(failure)
    }
}

fn upstream(answer: Answer) -> Upstream {
    Upstream {
        expires_at: crate::ytdlp::expiry(&answer.url),
        url: answer.url,
        mime: answer.mime,
        headers: vec![("User-Agent".to_owned(), PLAYER_AGENT.to_owned())],
    }
}

/// Una identidad mala da dirección pero no deja bajar la canción: se comprueba antes de guardarla.
async fn fresh(http: &reqwest::Client, video_id: &str) -> AppResult<(Identity, Answer)> {
    let identity = open(http, video_id).await?;
    let answer = player(http, video_id, &identity).await?;
    let status = http
        .get(&answer.url)
        .header(USER_AGENT, PLAYER_AGENT)
        .header(RANGE, format!("bytes=0-{}", answer.size - 1))
        .send()
        .await?
        .status();
    if !status.is_success() {
        return Err(AppError::Network(format!("el audio respondió {status}")));
    }
    Ok((identity, answer))
}

async fn open(http: &reqwest::Client, video_id: &str) -> AppResult<Identity> {
    let mut response = http
        .get(format!(
            "{SITE}/watch?v={video_id}&bpctr=9999999999&has_verified=1&hl=en"
        ))
        .header(USER_AGENT, PAGE_AGENT)
        .header("Accept-Language", "en-US,en;q=0.5")
        .header(COOKIE, "CONSENT=YES+cb")
        .send()
        .await?
        .error_for_status()?;
    let cookies = response
        .headers()
        .get_all(SET_COOKIE)
        .iter()
        .filter_map(|value| value.to_str().ok()?.split(';').next())
        .collect::<Vec<_>>()
        .join("; ");
    let mut page = Vec::new();
    while let Some(bytes) = response.chunk().await? {
        page.extend_from_slice(&bytes);
    }
    let page = String::from_utf8_lossy(&page);
    let visitor = between(&page, "\"visitorData\":\"", '"')
        .ok_or_else(|| AppError::Network("la página no trae visitorData".to_owned()))?;
    Ok(Identity {
        visitor: visitor.to_owned(),
        cookies,
        timestamp: between(&page, "\"STS\":", ',').and_then(|v| v.trim().parse().ok()),
        created: Instant::now(),
    })
}

async fn player(http: &reqwest::Client, video_id: &str, identity: &Identity) -> AppResult<Answer> {
    let mut body = json!({
        "context": { "client": {
            "clientName": "VISIONOS", "clientVersion": CLIENT_VERSION,
            "deviceMake": "Apple", "deviceModel": "RealityDevice17,1",
            "userAgent": PLAYER_AGENT, "osName": "visionOS", "osVersion": "26.5.23O471",
            "hl": "en", "timeZone": "UTC", "utcOffsetMinutes": 0
        }},
        "videoId": video_id
    });
    if let Some(timestamp) = identity.timestamp {
        body["playbackContext"] = json!({ "contentPlaybackContext": {
            "html5Preference": "HTML5_PREF_WANTS", "signatureTimestamp": timestamp
        }});
    }
    let root: Value = http
        .post(format!("{SITE}/youtubei/v1/player?prettyPrint=false"))
        .header(USER_AGENT, PLAYER_AGENT)
        .header("X-Youtube-Client-Name", "VISIONOS")
        .header("X-Youtube-Client-Version", CLIENT_VERSION)
        .header("X-Goog-Visitor-Id", &identity.visitor)
        .header(ORIGIN, SITE)
        .header("Sec-Fetch-Mode", "navigate")
        .header(COOKIE, &identity.cookies)
        .json(&body)
        .send()
        .await?
        .error_for_status()?
        .json()
        .await?;
    player_response::parse(&root)
}

fn between<'a>(text: &'a str, start: &str, end: char) -> Option<&'a str> {
    text.split_once(start)?.1.split(end).next()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_page_values() {
        let page = r#"{"STS":20440,"visitorData":"Cgt%3D","x":1}"#;
        assert_eq!(between(page, "\"visitorData\":\"", '"'), Some("Cgt%3D"));
        assert_eq!(between(page, "\"STS\":", ','), Some("20440"));
        assert_eq!(between(page, "\"nada\":", ','), None);
    }

    /// Con red: `cargo test --release direct_live -- --ignored --nocapture`
    #[tokio::test]
    #[ignore = "usa la red"]
    async fn direct_live() {
        let direct = Direct::default();
        let audio = reqwest::Client::new();
        for id in [
            "4NRXx6U8ABQ",
            "kJQP7kiw5Fk",
            "JGwWNGJdvx8",
            "9bZkp7q19f0",
            "fJ9rUzIMcZQ",
            "hT_nvWreIhg",
        ] {
            let start = Instant::now();
            let found = direct.resolve(id).await;
            let took = start.elapsed().as_millis();
            let Ok(found) = found else {
                println!("{id} {took} ms ERROR {:?}", found.err());
                continue;
            };
            // Los mismos tramos que pide el proxy.
            let mut offset = 0u64;
            let mut statuses = Vec::new();
            for size in [3u64, 8, 8] {
                let end = offset + size * 1024 * 1024 - 1;
                let response = audio
                    .get(&found.url)
                    .header(USER_AGENT, PLAYER_AGENT)
                    .header(RANGE, format!("bytes={offset}-{end}"))
                    .send()
                    .await
                    .expect("audio");
                let status = response.status().as_u16();
                statuses.push(status);
                if status != 206 {
                    break;
                }
                offset += response.bytes().await.expect("bytes").len() as u64;
                if offset <= end {
                    break;
                }
            }
            println!("{id} {took} ms {} {statuses:?} {offset} bytes", found.mime);
        }
    }
}
