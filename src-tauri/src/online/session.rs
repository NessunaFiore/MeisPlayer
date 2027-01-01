//! Mantiene la conexión con la sala y el reproductor de acuerdo con ella.

use std::collections::HashMap;
use std::sync::Arc;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use serde::Serialize;
use tokio::sync::mpsc;

use super::mirror::Mirror;
use super::protocol::{Incoming, Request, RoomState};
use super::room::{Me, Online};
use super::socket::{Heard, Socket};
use crate::error::{AppError, AppResult};
use crate::model::Track;

const WATCH: Duration = Duration::from_millis(300);
const PING: Duration = Duration::from_secs(30);
/// Sin noticias en este tiempo, la conexión está muerta.
const SILENCE: Duration = Duration::from_secs(75);
/// Cada cuánto se revisa que el minuto siga cerca del de la sala.
const DRIFT: Duration = Duration::from_secs(10);
const RETRIES: u32 = 40;

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Join {
    t: &'static str,
    /// Secreto de esta app: permite volver a la sala como la misma persona.
    me: String,
    name: String,
    photo: Option<String>,
    seeds: Vec<String>,
    host_key: Option<String>,
}

impl Join {
    pub fn new(me: String, who: Me, seeds: Vec<String>, host_key: Option<String>) -> Self {
        let (name, photo) = (who.name, who.photo);
        Self {
            t: "join",
            me,
            name,
            photo,
            seeds,
            host_key,
        }
    }
}

pub struct Ticket {
    pub code: String,
    pub join: Join,
}

pub async fn connect(http: &reqwest::Client, ticket: &Ticket) -> AppResult<Socket> {
    let mut socket = Socket::open(http, &ticket.code).await?;
    socket.say(serde_json::to_string(&ticket.join)?).await?;
    Ok(socket)
}

fn clock() -> i64 {
    let since = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default();
    i64::try_from(since.as_millis()).unwrap_or_default()
}

pub(super) struct Session {
    pub(super) online: Arc<Online>,
    pub(super) me: String,
    pub(super) state: Option<RoomState>,
    /// Reloj de aquí menos el del servidor.
    pub(super) offset: i64,
    pub(super) mirror: Mirror,
    /// Canciones ya buscadas, por id de la sala. `None`: no se encontró.
    pub(super) found: HashMap<String, Option<Track>>,
    /// Se mandó un cambio y aún no llega la cola nueva.
    pub(super) waiting: Option<Instant>,
    /// Canciones con las que empieza la sala; hasta que estén, no se toca lo que suena.
    pub(super) starting: usize,
    /// Último elemento de la sala para el que ya se pidieron recomendaciones conjuntas.
    pub(super) extended_for: Option<String>,
    pub(super) outbox: Vec<Request>,
}

pub async fn run(
    online: Arc<Online>,
    ticket: Ticket,
    first: Socket,
    mut inbox: mpsc::Receiver<Request>,
) {
    let mut session = Session {
        online: online.clone(),
        me: String::new(),
        state: None,
        offset: 0,
        mirror: Mirror::default(),
        found: HashMap::new(),
        waiting: None,
        starting: 0,
        extended_for: None,
        outbox: vec![],
    };
    if ticket.join.host_key.is_some() {
        session.bring_queue();
    }
    let mut socket = Some(first);
    let mut tries = 0;
    loop {
        let reason = match socket.take() {
            Some(open) => session.talk(open, &mut inbox, &mut tries).await,
            None => match connect(&online.http, &ticket).await {
                Ok(open) => {
                    socket = Some(open);
                    continue;
                }
                Err(AppError::NotFound) => Some("over"),
                Err(_) => None,
            },
        };
        if let Some(reason) = reason {
            return online.ended(reason);
        }
        tries += 1;
        if tries > RETRIES {
            return online.ended("lost");
        }
        online.update(|s| s.connected = false);
        tokio::time::sleep(Duration::from_secs(u64::from(tries.min(15)))).await;
    }
}

impl Session {
    /// Devuelve el motivo si la party terminó, o nada si solo se cortó.
    async fn talk(
        &mut self,
        mut socket: Socket,
        inbox: &mut mpsc::Receiver<Request>,
        tries: &mut u32,
    ) -> Option<&'static str> {
        let mut watch = tokio::time::interval(WATCH);
        let mut ping = tokio::time::interval(PING);
        let (mut heard, mut checked) = (Instant::now(), Instant::now());
        self.waiting = None;
        loop {
            tokio::select! {
                message = socket.hear() => match message {
                    Heard::Text(text) => {
                        heard = Instant::now();
                        *tries = 0;
                        self.receive(&text).await;
                    }
                    Heard::Over(4000 | 4004) => return Some("over"),
                    Heard::Over(4009) => return Some("full"),
                    // La misma app entró por otra conexión, o el servidor no la entiende.
                    Heard::Over(_) => return Some("lost"),
                    Heard::Lost => return None,
                },
                Some(request) = inbox.recv() => self.outbox.push(request),
                _ = watch.tick() => {
                    let changed = self.look();
                    if self.waiting.is_none() && (changed || checked.elapsed() > DRIFT) {
                        checked = Instant::now();
                        self.apply().await;
                    }
                }
                _ = ping.tick() => {
                    if heard.elapsed() > SILENCE || socket.say("ping".to_owned()).await.is_err() {
                        return None;
                    }
                }
            }
            for request in std::mem::take(&mut self.outbox) {
                let text = serde_json::to_string(&request).unwrap_or_default();
                if socket.say(text).await.is_err() {
                    return None;
                }
            }
        }
    }

    async fn receive(&mut self, text: &str) {
        match serde_json::from_str(text) {
            Ok(Incoming::Welcome { id, host }) => {
                self.me.clone_from(&id);
                self.online.update(|s| (s.me, s.host) = (Some(id), host));
            }
            Ok(Incoming::State(mut state)) => {
                self.offset = clock() - state.now;
                state.now = clock();
                self.waiting = None;
                self.state = Some(*state);
                self.show();
                self.apply().await;
            }
            Ok(Incoming::Refused { why }) => {
                self.waiting = None;
                if std::mem::take(&mut self.starting) > 0 {
                    // Los números ya no coinciden con los que se esperaban.
                    self.found.clear();
                    self.mirror = Mirror::default();
                }
                // "Tarde" es normal: otra persona pulsó lo mismo antes.
                if why != "late" {
                    self.online.emit("online://refused", why);
                }
                self.apply().await;
            }
            // Respuesta al "ping".
            Err(_) => {}
        }
    }

    pub(super) fn position(&self, state: &RoomState) -> i64 {
        let past = clock() - self.offset - state.at;
        state.position_ms + if state.playing { past.max(0) } else { 0 }
    }

    fn show(&self) {
        let room = self.state.clone().map(|mut room| {
            room.position_ms = self.position(&room);
            room
        });
        self.online.update(|s| (s.room, s.connected) = (room, true));
    }
}
