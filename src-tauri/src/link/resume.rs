//! Seguir aquí lo que quedó en pausa en el teléfono, sin abrir «Dispositivos»: la música continúa
//! donde se pulsa reproducir. Si el teléfono se desconecta en pausa, se sigue con lo que se sabía.

use std::sync::Arc;
use std::time::{Duration, Instant};

use super::hub::Hub;
use super::protocol::{Action, LinkTrack, Playback};
use crate::error::AppResult;

/// Lo que tarda, como mucho, en llegar la música pedida.
const ANSWER: Duration = Duration::from_secs(15);
/// Un corte breve no cuenta como desconexión.
const GRACE: Duration = Duration::from_secs(10);

/// Desde dónde se sigue.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) struct Wanted {
    /// Canciones que se saltan.
    skip: usize,
    /// Desde el principio de la canción.
    restart: bool,
}

impl Wanted {
    /// `None` si la orden no hace sonar nada.
    fn of(action: Action, value: Option<f64>) -> Option<Self> {
        let (skip, restart) = match action {
            Action::Play => (0, false),
            Action::Previous => (0, true),
            Action::Next => (1, true),
            Action::Jump => (value.unwrap_or_default().max(0.0) as usize + 1, true),
            _ => return None,
        };
        Some(Self { skip, restart })
    }

    fn from(self, mut tracks: Vec<LinkTrack>, position_ms: u32) -> (Vec<LinkTrack>, u32) {
        let skip = self.skip.min(tracks.len().saturating_sub(1));
        tracks.drain(..skip);
        (tracks, if self.restart { 0 } else { position_ms })
    }
}

/// Lo que dejó en pausa el teléfono que lleva la música.
#[derive(Debug, Clone)]
pub(super) struct Kept {
    device: String,
    tracks: Vec<LinkTrack>,
    position_ms: u32,
    lost: Option<Instant>,
}

#[derive(Debug, Default)]
pub(super) struct Resume {
    asked: Option<(Wanted, Instant)>,
    kept: Option<Kept>,
}

impl Resume {
    /// Lo pedido, si lo que llega es la respuesta.
    pub fn answer(&mut self) -> Option<Wanted> {
        let (wanted, at) = self.asked.take()?;
        (at.elapsed() < ANSWER).then_some(wanted)
    }

    fn waiting(&self) -> bool {
        self.asked.is_some_and(|(_, at)| at.elapsed() < ANSWER)
    }

    fn keep(&mut self, device: &str, playback: &Playback, upcoming: &[LinkTrack]) {
        let Some(track) = &playback.track else {
            self.kept = None;
            return;
        };
        let same = self.kept.as_ref().is_some_and(|k| {
            k.device == device
                && k.position_ms == playback.position_ms
                && k.tracks.first() == Some(track)
                && k.tracks.get(1..) == Some(upcoming)
        });
        if same {
            if let Some(kept) = &mut self.kept {
                kept.lost = None;
            }
            return;
        }
        let mut tracks = vec![track.clone()];
        tracks.extend_from_slice(upcoming);
        self.kept = Some(Kept {
            device: device.to_owned(),
            tracks,
            position_ms: playback.position_ms,
            lost: None,
        });
    }

    /// El teléfono no está. Pasado el margen, devuelve lo que dejó.
    fn missing(&mut self, now: Instant) -> Option<Kept> {
        let lost = *self.kept.as_mut()?.lost.get_or_insert(now);
        if now.duration_since(lost) < GRACE {
            return None;
        }
        self.kept.take()
    }
}

impl Hub {
    /// Recuerda lo que el teléfono tiene en pausa por si se va. [`here`]: suena algo aquí.
    pub(super) fn remember(self: &Arc<Self>, here: bool) {
        let device = self.outlet.device();
        let left = {
            let inner = self.lock();
            let mut resume = self.outlet.resume();
            let now = Instant::now();
            let find = |id: &str| {
                let mut links = inner.links.iter();
                links.find(|l| l.device == id && l.active() && l.open() && !l.silent(now))
            };
            if here {
                resume.kept = None;
                return;
            }
            if let Some(id) = device {
                match find(&id).and_then(|l| Some((l.heard()?, &l.upcoming))) {
                    Some((p, upcoming)) if !p.sounds() => resume.keep(&id, &p, upcoming),
                    _ => resume.kept = None,
                }
                return;
            }
            let Some(id) = resume.kept.as_ref().map(|k| k.device.clone()) else {
                return;
            };
            // Ha vuelto y ya no lleva la música.
            if find(&id).is_some_and(|l| l.heard().is_some()) {
                resume.kept = None;
                return;
            }
            resume.missing(now)
        };
        if let Some(kept) = left {
            self.adopt(kept.device, kept.tracks, kept.position_ms, false);
        }
    }

    /// Está en pausa allí y se pide que suene: sigue aquí. `false` si no es el caso.
    pub(super) fn bring(self: &Arc<Self>, action: Action, value: Option<f64>) -> bool {
        let Some(wanted) = Wanted::of(action, value) else {
            return false;
        };
        let device = self.outlet.device();
        if device.as_deref().is_some_and(|id| self.sounding(id)) {
            return false;
        }
        if let Some(id) = device {
            if self.outlet.resume().waiting() {
                return true;
            }
            self.outlet.resume().asked = Some((wanted, Instant::now()));
            if self.pull(&id).is_ok() {
                return true;
            }
            self.outlet.resume().asked = None;
        }
        let Some(kept) = self.outlet.resume().kept.take() else {
            return false;
        };
        let (tracks, position_ms) = wanted.from(kept.tracks, kept.position_ms);
        self.adopt(kept.device, tracks, position_ms, true);
        true
    }

    pub(super) fn sounding(&self, device: &str) -> bool {
        let inner = self.lock();
        let mut links = inner.links.iter().filter(|l| l.device == device);
        links.any(|l| l.heard().is_some_and(|p| p.sounds()))
    }

    /// Lo que llega del teléfono, ajustado a lo que se pidió desde aquí.
    pub(super) fn received(
        self: &Arc<Self>,
        device: String,
        tracks: Vec<LinkTrack>,
        position_ms: u32,
        playing: bool,
    ) {
        let wanted = self.outlet.resume().answer();
        match wanted {
            Some(wanted) => {
                let (tracks, position_ms) = wanted.from(tracks, position_ms);
                self.adopt(device, tracks, position_ms, true);
            }
            None => self.adopt(device, tracks, position_ms, playing),
        }
    }

    fn adopt(
        self: &Arc<Self>,
        device: String,
        tracks: Vec<LinkTrack>,
        position_ms: u32,
        playing: bool,
    ) {
        let (hub, turn) = (self.clone(), self.outlet.turn());
        tokio::spawn(async move {
            hub.take(&device, tracks, position_ms, playing, turn).await;
        });
    }

    /// Cuándo sonó este equipo por última vez, también antes de abrir la app.
    pub(super) async fn recall(&self) -> AppResult<()> {
        let last: Option<i64> = self
            .finder
            .db
            .call(|c| {
                let sql = "SELECT MAX(played_at) FROM play_history";
                Ok(c.query_row(sql, [], |row| row.get(0))?)
            })
            .await?;
        self.outlet.heard_here(last.unwrap_or_default() * 1000);
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn song(title: &str) -> LinkTrack {
        LinkTrack {
            title: title.to_owned(),
            ..LinkTrack::default()
        }
    }

    #[test]
    fn continues_from_the_right_place() {
        let queue = || vec![song("a"), song("b"), song("c")];
        let from = |action, value| {
            let (tracks, at) = Wanted::of(action, value).expect("suena").from(queue(), 500);
            (tracks[0].title.clone(), at)
        };
        assert_eq!(from(Action::Play, None), ("a".to_owned(), 500));
        assert_eq!(from(Action::Previous, None), ("a".to_owned(), 0));
        assert_eq!(from(Action::Next, None), ("b".to_owned(), 0));
        assert_eq!(from(Action::Jump, Some(1.0)), ("c".to_owned(), 0));
        assert_eq!(from(Action::Jump, Some(90.0)), ("c".to_owned(), 0));
        assert_eq!(Wanted::of(Action::Pause, None), None);
        assert_eq!(Wanted::of(Action::Volume, Some(0.5)), None);
    }

    #[test]
    fn a_phone_that_leaves_while_paused_is_not_lost() {
        let now = Instant::now();
        let mut resume = Resume::default();
        let paused = Playback {
            track: Some(song("a")),
            position_ms: 7,
            ..Playback::default()
        };
        resume.keep("tel", &paused, &[song("b")]);
        assert!(resume.missing(now).is_none());
        // Volvió a tiempo: el margen empieza de nuevo.
        resume.keep("tel", &paused, &[song("b")]);
        assert!(resume.missing(now + GRACE).is_none());
        let kept = resume.missing(now + GRACE * 2).expect("lo que dejó");
        assert_eq!((kept.tracks.len(), kept.position_ms), (2, 7));
        assert!(resume.missing(now + GRACE * 3).is_none());
    }
}
