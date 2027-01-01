//! Una conexión abierta con un teléfono: numeración, cifrado y lo último que se le contó.

use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use tokio::sync::mpsc;

use super::crypto::{self, Key};
use super::protocol::{Down, LinkTrack, Message, Playback, Up};
use crate::error::{AppError, AppResult};

const REFRESH: Duration = Duration::from_secs(5);
const PING: Duration = Duration::from_secs(10);
/// El teléfono da señales cada 5 s; con más silencio se quedó sin conexión.
const SILENCE: Duration = Duration::from_secs(15);
/// Desvío de posición que se considera un salto.
const DRIFT_MS: u32 = 1500;

pub struct Connection {
    pub device: String,
    pub sid: String,
    key: Key,
    echo: String,
    lines: mpsc::Sender<String>,
    sent: u64,
    received: u64,
    told: Option<(Playback, Instant)>,
    told_queue: Option<u32>,
    spoke: Instant,
    /// Lo que suena en el teléfono.
    playback: Option<Playback>,
    /// Cuándo lo contó.
    heard_at: Instant,
    /// Última vez que sonó, en milisegundos del reloj de este equipo.
    pub sounded: i64,
    pub upcoming: Vec<LinkTrack>,
    /// Último mensaje suyo.
    last: Instant,
    /// Da señales también en pausa. Las versiones anteriores a la 2.6.2 no lo hacen.
    beats: bool,
}

impl Connection {
    pub fn new(
        device: &str,
        key: Key,
        echo: String,
        lines: mpsc::Sender<String>,
    ) -> AppResult<Self> {
        Ok(Self {
            device: device.to_owned(),
            sid: crypto::encode(&crypto::random::<12>()?),
            key,
            echo,
            lines,
            sent: 0,
            received: 0,
            told: None,
            told_queue: None,
            spoke: Instant::now(),
            playback: None,
            heard_at: Instant::now(),
            sounded: 0,
            upcoming: Vec::new(),
            last: Instant::now(),
            beats: false,
        })
    }

    /// El teléfono ya demostró que tiene la clave en esta conexión.
    pub fn active(&self) -> bool {
        self.received > 0
    }

    pub fn hear(&mut self, playback: Playback) {
        let idle = if playback.sounds() {
            Some(0)
        } else {
            playback.idle_ms
        };
        if let Some(idle) = idle.and_then(|ms| i64::try_from(ms).ok()) {
            self.sounded = clock() - idle;
        } else if self.playback.as_ref().is_some_and(Playback::sounds) {
            self.sounded = clock();
        }
        self.playback = Some(playback);
        self.heard_at = Instant::now();
    }

    /// Lo que suena en el teléfono, con el minuto por el que va ahora.
    pub fn heard(&self) -> Option<Playback> {
        let mut now = self.playback.clone()?;
        if now.playing {
            let run = u32::try_from(self.heard_at.elapsed().as_millis()).unwrap_or(u32::MAX);
            let end = now.duration_ms.filter(|d| *d > 0).unwrap_or(u32::MAX);
            now.position_ms = now.position_ms.saturating_add(run).min(end);
        }
        Some(now)
    }

    /// Se cortó sin avisar: lleva demasiado callado para lo que está haciendo.
    pub fn silent(&self, now: Instant) -> bool {
        let speaks = self.beats || self.playback.as_ref().is_some_and(|p| p.playing);
        self.active() && speaks && now.duration_since(self.last) > SILENCE
    }

    pub fn open(&self) -> bool {
        !self.lines.is_closed()
    }

    /// `false` si ya no hay nadie al otro lado.
    pub fn send(&mut self, message: Message) -> bool {
        self.sent += 1;
        self.spoke = Instant::now();
        let down = Down {
            echo: self.echo.clone(),
            sid: self.sid.clone(),
            seq: self.sent,
            message,
        };
        match crypto::seal(&self.key, "pc", &down) {
            Ok(line) => self.lines.try_send(line).is_ok(),
            Err(error) => {
                tracing::warn!(%error, "no se pudo cifrar un mensaje");
                false
            }
        }
    }

    /// Un mensaje repetido o de otra conexión no se acepta.
    pub fn accept(&mut self, up: Up) -> AppResult<Message> {
        if up.sid != self.sid || up.seq <= self.received {
            return Err(AppError::AuthRequired);
        }
        // El primero solo es el saludo.
        self.beats |= self.received > 0 && matches!(up.message, Message::Ping);
        self.received = up.seq;
        self.last = Instant::now();
        Ok(up.message)
    }

    /// Cuenta lo que suena aquí, solo si cambió o pasó un rato.
    pub fn tell(
        &mut self,
        now: &Playback,
        version: u32,
        upcoming: impl FnOnce() -> Vec<LinkTrack>,
    ) -> bool {
        let mut alive = true;
        if self
            .told
            .as_ref()
            .is_none_or(|(old, at)| changed(old, now, at.elapsed()))
        {
            self.told = Some((now.clone(), Instant::now()));
            alive = self.send(Message::State {
                playback: now.clone(),
            });
        }
        if alive && self.told_queue != Some(version) {
            self.told_queue = Some(version);
            alive = self.send(Message::Upcoming { tracks: upcoming() });
        }
        if alive && self.spoke.elapsed() >= PING {
            alive = self.send(Message::Ping);
        }
        alive
    }
}

/// Milisegundos desde 1970.
pub(super) fn clock() -> i64 {
    let now = SystemTime::now().duration_since(UNIX_EPOCH);
    now.map_or(0, |d| i64::try_from(d.as_millis()).unwrap_or(i64::MAX))
}

fn changed(old: &Playback, now: &Playback, elapsed: Duration) -> bool {
    let run = u32::try_from(elapsed.as_millis()).unwrap_or(u32::MAX);
    let expected = old
        .position_ms
        .saturating_add(if old.playing { run } else { 0 });
    old.track != now.track
        || old.party != now.party
        || old.playing != now.playing
        || old.loading != now.loading
        || old.duration_ms != now.duration_ms
        || old.shuffle != now.shuffle
        || old.repeat != now.repeat
        || (old.volume - now.volume).abs() > 0.004
        || expected.abs_diff(now.position_ms) > DRIFT_MS
        || (now.playing && elapsed >= REFRESH)
        // Pasó a llevar la música después de lo último que se contó.
        || now.idle_ms.is_some_and(|ms| ms + 2_000 < u64::from(run))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn speaks_only_when_something_changed() {
        let (lines, mut out) = mpsc::channel(8);
        let mut link = Connection::new("a", [1; 32], "eco".to_owned(), lines).expect("link");
        let mut now = Playback {
            playing: true,
            ..Playback::default()
        };
        assert!(link.tell(&now, 1, Vec::new));
        assert!(link.tell(&now, 1, Vec::new));
        assert_eq!(out.len(), 2);
        now.position_ms = 60_000;
        assert!(link.tell(&now, 1, Vec::new));
        assert_eq!(out.len(), 3);
        let first: Down =
            crypto::open(&[1; 32], "pc", &out.try_recv().expect("line")).expect("down");
        assert_eq!((first.echo.as_str(), first.seq), ("eco", 1));
        drop(out);
        now.playing = false;
        assert!(!link.tell(&now, 1, Vec::new));
    }

    #[test]
    fn a_phone_that_goes_quiet_is_gone() {
        let (lines, _out) = mpsc::channel(8);
        let mut link = Connection::new("a", [1; 32], String::new(), lines).expect("link");
        let sid = link.sid.clone();
        let up = |seq, message| Up {
            sid: sid.clone(),
            seq,
            message,
        };
        let later = Instant::now() + SILENCE * 2;
        link.accept(up(1, Message::Ping)).expect("saludo");
        // Una versión anterior, en pausa, calla sin haberse ido.
        link.hear(Playback::default());
        assert!(!link.silent(later));
        link.hear(Playback {
            playing: true,
            ..Playback::default()
        });
        assert!(link.silent(later) && !link.silent(Instant::now()));
        link.hear(Playback::default());
        link.accept(up(2, Message::Ping)).expect("señal");
        assert!(link.silent(later));
    }

    #[test]
    fn rejects_repeated_messages() {
        let (lines, _out) = mpsc::channel(8);
        let mut link = Connection::new("a", [1; 32], String::new(), lines).expect("link");
        let up = |sid: &str, seq| Up {
            sid: sid.to_owned(),
            seq,
            message: Message::Ping,
        };
        let sid = link.sid.clone();
        assert!(link.accept(up("otra", 1)).is_err() && !link.active());
        assert!(link.accept(up(&sid, 1)).is_ok() && link.active());
        assert!(link.accept(up(&sid, 1)).is_err());
        assert!(link.accept(up(&sid, 2)).is_ok());
    }
}
