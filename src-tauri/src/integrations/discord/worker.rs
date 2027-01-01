use std::sync::mpsc::{channel, RecvTimeoutError, Sender};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use serde_json::Value;
use tauri::{AppHandle, Manager};

use super::activity::{build, Card};
use super::cover;
use super::ipc::Pipe;
use crate::app::AppState;
use crate::model::{LyricsDoc, PlayerState, PlayerStatus, Settings, Track};

const TICK: Duration = Duration::from_secs(2);
const PAUSE_LIMIT: Duration = Duration::from_secs(300);
/// Discord limita la frecuencia de cambios.
const MIN_GAP: Duration = Duration::from_secs(4);
const CLIENT: &str = include_str!("../../../resources/discord.json");

pub enum Message {
    State(Box<PlayerState>),
    Position(u32),
    Settings(Box<Settings>),
}

struct Now {
    track: Track,
    cover: Option<String>,
    lyrics: Option<LyricsDoc>,
}

struct Worker {
    app: AppHandle,
    client_id: String,
    fallback: String,
    settings: Settings,
    state: Option<PlayerState>,
    now: Option<Now>,
    position: u32,
    /// Instante de arranque de la pista, para detectar saltos.
    started: u64,
    paused_since: Option<Instant>,
    pipe: Option<Pipe>,
    sent: Option<Value>,
    sent_at: Option<Instant>,
    retry_at: Instant,
    nonce: u64,
}

fn unix() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |d| d.as_secs())
}

impl Worker {
    fn receive(&mut self, message: Message) {
        match message {
            Message::Settings(settings) => self.settings = *settings,
            Message::Position(ms) => self.position = ms,
            Message::State(state) => {
                self.position = state.position_ms;
                let playing = state.status == PlayerStatus::Playing;
                self.paused_since = match self.paused_since {
                    _ if playing => None,
                    since => since.or_else(|| Some(Instant::now())),
                };
                self.state = Some(*state);
            }
        }
    }

    /// Portada y letra se buscan una vez por canción.
    fn load(&mut self) {
        let item = self.state.as_ref().and_then(|s| s.item.as_ref());
        let Some(track) = item.map(|i| &i.track) else {
            self.now = None;
            return;
        };
        if self.now.as_ref().is_some_and(|n| n.track.id == track.id) {
            return;
        }
        let track = track.clone();
        let state = self.app.state::<AppState>();
        let (cover, lyrics) = tauri::async_runtime::block_on(async {
            let cover = cover::public(&state.downloads.tools.http, &track).await;
            (cover, crate::lyrics::discover(&state.lyrics, &track).await)
        });
        self.now = Some(Now {
            track,
            cover,
            lyrics,
        });
    }

    fn line(&self) -> Option<&str> {
        let doc = self.now.as_ref()?.lyrics.as_ref().filter(|d| d.synced)?;
        let position = i64::from(self.position) + i64::from(doc.offset_ms);
        doc.lines
            .iter()
            .take_while(|l| l.at_ms.is_some_and(|at| i64::from(at) <= position))
            .last()
            .map(|l| l.text.as_str())
    }

    fn desired(&mut self) -> Option<Value> {
        let expired = self
            .paused_since
            .is_some_and(|t| t.elapsed() >= PAUSE_LIMIT);
        if !self.settings.discord || expired {
            return None;
        }
        let state = self.state.as_ref()?;
        let playing = state.status == PlayerStatus::Playing;
        if !playing && state.status != PlayerStatus::Paused {
            return None;
        }
        let duration = u64::from(state.duration_ms.unwrap_or(0) / 1000);
        let start = unix().saturating_sub(u64::from(self.position / 1000));
        // El mismo arranque, salvo salto: así no se reenvía cada segundo.
        if start.abs_diff(self.started) > 3 {
            self.started = start;
        }
        let now = self.now.as_ref()?;
        let card = Card {
            title: &now.track.title,
            artist: &now.track.artists.join(", "),
            album: now.track.album.as_deref().unwrap_or_default(),
            cover: now.cover.as_deref(),
            lyric: self
                .line()
                .filter(|_| self.settings.discord_lyrics && playing),
            span: (playing && duration > 0).then(|| (self.started, self.started + duration)),
        };
        let generic = crate::integrations::texts::of(self.settings.language).listening;
        let hidden = self.settings.discord_hide_title.then_some(generic);
        Some(build(&card, hidden, &self.fallback))
    }

    fn publish(&mut self) {
        if self.settings.discord {
            self.load();
        }
        let wanted = self.desired();
        if wanted == self.sent || self.sent_at.is_some_and(|at| at.elapsed() < MIN_GAP) {
            return;
        }
        if self.pipe.is_none() {
            if wanted.is_none() || Instant::now() < self.retry_at {
                return;
            }
            self.retry_at = Instant::now() + Duration::from_secs(15);
            self.pipe = Pipe::connect(&self.client_id).ok();
        }
        let Some(pipe) = self.pipe.as_mut() else {
            return;
        };
        self.nonce += 1;
        match pipe.set(wanted.as_ref(), self.nonce) {
            Ok(()) => {
                self.sent = wanted;
                self.sent_at = Some(Instant::now());
            }
            // Discord se cerró: se vuelve a intentar más tarde.
            Err(_) => {
                self.pipe = None;
                self.sent = None;
            }
        }
    }
}

pub fn start(app: AppHandle, settings: Settings) -> Sender<Message> {
    let (sender, receiver) = channel();
    let config: Value = serde_json::from_str(CLIENT).unwrap_or_default();
    let text = |key: &str| config[key].as_str().unwrap_or_default().to_owned();
    let mut worker = Worker {
        app,
        client_id: {
            let id = text("app_public_client_id");
            if id.is_empty() {
                text("client_id")
            } else {
                id
            }
        },
        fallback: text("large_image_fallback"),
        settings,
        state: None,
        now: None,
        position: 0,
        started: 0,
        paused_since: None,
        pipe: None,
        sent: None,
        sent_at: None,
        retry_at: Instant::now(),
        nonce: 0,
    };
    std::thread::spawn(move || loop {
        match receiver.recv_timeout(TICK) {
            Ok(message) => {
                worker.receive(message);
                while let Ok(more) = receiver.try_recv() {
                    worker.receive(more);
                }
            }
            Err(RecvTimeoutError::Timeout) => {}
            Err(RecvTimeoutError::Disconnected) => return,
        }
        worker.publish();
    });
    sender
}
