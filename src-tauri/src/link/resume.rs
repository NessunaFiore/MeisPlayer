//! Seguir aquí lo que quedó en pausa en el teléfono, sin abrir «Dispositivos»: la música continúa
//! donde se pulsa reproducir. Si el teléfono se desconecta en pausa, se sigue con lo que se sabía.

use std::sync::Arc;
use std::time::{Duration, Instant};

use super::hub::Hub;
use super::protocol::{Action, LinkTrack, Playback};
use crate::error::AppResult;

/// Lo que tarda, como mucho, en llegar la música pedida.
pub(super) const ANSWER: Duration = Duration::from_secs(15);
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
    /// `None` si la orden no hace sonar nada: pasar de canción en pausa no lo hace.
    pub(super) fn of(action: Action, value: Option<f64>) -> Option<Self> {
        let (skip, restart) = match action {
            Action::Play => (0, false),
            Action::Jump => (value.unwrap_or_default().max(0.0) as usize + 1, true),
            _ => return None,
        };
        Some(Self { skip, restart })
    }

    pub(super) fn from(
        self,
        mut tracks: Vec<LinkTrack>,
        position_ms: u32,
    ) -> (Vec<LinkTrack>, u32) {
        let skip = self.skip.min(tracks.len().saturating_sub(1));
        tracks.drain(..skip);
        (tracks, if self.restart { 0 } else { position_ms })
    }
}

/// Lo que dejó en pausa el teléfono que lleva la música.
#[derive(Debug, Clone)]
pub(super) struct Kept {
    pub device: String,
    pub tracks: Vec<LinkTrack>,
    pub position_ms: u32,
    lost: Option<Instant>,
}

#[derive(Debug, Default)]
pub(super) struct Resume {
    asked: Option<(Wanted, Instant)>,
    /// Desde que se pidió hasta que suena aquí.
    bringing: Option<Instant>,
    /// Cuándo se dejó de esperar al teléfono.
    gave_up: Option<Instant>,
    kept: Option<Kept>,
}

impl Resume {
    /// Lo pedido, si lo que llega es la respuesta.
    pub fn answer(&mut self) -> Option<Wanted> {
        let (wanted, at) = self.asked.take()?;
        (at.elapsed() < ANSWER).then_some(wanted)
    }

    pub fn waiting(&self) -> bool {
        self.asked.is_some_and(|(_, at)| at.elapsed() < ANSWER)
    }

    pub fn ask(&mut self, wanted: Wanted, now: Instant) {
        self.asked = Some((wanted, now));
        self.bringing = Some(now);
    }

    /// No se pudo pedir, o no se encontró.
    pub fn drop_request(&mut self) {
        (self.asked, self.bringing) = (None, None);
    }

    /// La pantalla lo muestra como cargando.
    pub fn bringing(&self) -> bool {
        self.bringing.is_some_and(|at| at.elapsed() < ANSWER)
    }

    /// El teléfono no contesta a lo pedido en `at`: se sigue con lo que se sabía de él.
    pub fn give_up(&mut self, at: Instant) -> Option<(Wanted, Kept)> {
        let (wanted, _) = self.asked.filter(|(_, asked)| *asked == at)?;
        let kept = self.kept.take()?;
        self.asked = None;
        self.gave_up = Some(Instant::now());
        Some((wanted, kept))
    }

    /// Respuesta a algo que ya se dejó de esperar: no para lo que suena aquí.
    pub fn too_late(&self, playing: bool) -> bool {
        !playing && self.gave_up.is_some_and(|at| at.elapsed() < ANSWER)
    }

    pub fn take_kept(&mut self) -> Option<Kept> {
        self.kept.take()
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
                (resume.kept, resume.bringing) = (None, None);
                self.outlet.held().sounding(true, now);
                return;
            }
            if let Some(id) = device {
                match find(&id).and_then(|l| Some((l.heard()?, &l.upcoming))) {
                    Some((p, upcoming)) if !p.sounds() => resume.keep(&id, &p, upcoming),
                    Some((p, _)) if p.sounds() => {
                        // Contestó sonando allí.
                        resume.drop_request();
                        resume.kept = None;
                        self.outlet.held().sounding(false, now);
                    }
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

    pub(super) fn sounding(&self, device: &str) -> bool {
        let inner = self.lock();
        let mut links = inner.links.iter().filter(|l| l.device == device);
        links.any(|l| l.heard().is_some_and(|p| p.sounds()))
    }

    /// Cuándo sonó este equipo por última vez, también antes de abrir la app.
    pub(super) async fn recall(&self) -> AppResult<()> {
        let last: Option<i64> = self
            .finder
            .db
            .call(|c| {
                let sql = "SELECT MAX(played_at) FROM play_history WHERE NOT received";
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
        assert_eq!(from(Action::Jump, Some(0.0)), ("b".to_owned(), 0));
        assert_eq!(from(Action::Jump, Some(1.0)), ("c".to_owned(), 0));
        assert_eq!(from(Action::Jump, Some(90.0)), ("c".to_owned(), 0));
        for quiet in [Action::Pause, Action::Next, Action::Previous] {
            assert_eq!(Wanted::of(quiet, None), None);
        }
        assert_eq!(Wanted::of(Action::Volume, Some(0.5)), None);
    }

    #[test]
    fn a_phone_that_does_not_answer_is_not_waited_for() {
        let at = Instant::now();
        let mut resume = Resume::default();
        let paused = Playback {
            track: Some(song("a")),
            position_ms: 7,
            ..Playback::default()
        };
        resume.keep("tel", &paused, &[]);
        resume.ask(Wanted::of(Action::Play, None).expect("suena"), at);
        assert!(resume.waiting() && resume.bringing());
        // Lo que se pidió después tiene su propio plazo.
        assert!(resume.give_up(at + GRACE).is_none());
        let (_, kept) = resume.give_up(at).expect("lo que se sabía");
        assert_eq!(kept.position_ms, 7);
        assert!(!resume.waiting() && resume.bringing());
        // Su respuesta, ya tarde, no para lo de aquí.
        assert!(resume.too_late(false) && !resume.too_late(true));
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
