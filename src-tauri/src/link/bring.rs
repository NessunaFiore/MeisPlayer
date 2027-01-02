//! Traer aquí la música que está en pausa en el teléfono, conteste él o no.

use std::sync::Arc;
use std::time::{Duration, Instant};

use super::hub::Hub;
use super::protocol::{Action, LinkTrack, Message, Playback};
use super::resume::{Wanted, ANSWER};

/// Lo que se espera al teléfono antes de seguir con lo que se sabía.
const PATIENCE: Duration = Duration::from_millis(2_500);

/// Lo que se pausó desde aquí sigue allí al reanudarlo durante este tiempo.
const HELD: Duration = Duration::from_secs(3 * 3600);
/// Justo después de la pausa, el teléfono aún puede contar que sonaba.
const SETTLE: Duration = Duration::from_secs(3);

/// Pasar de canción en pausa se ve enseguida, sin que empiece a sonar.
pub(super) fn pass(p: &mut Playback, next: &mut Vec<LinkTrack>, forward: bool) {
    if p.sounds() || (forward && next.is_empty()) {
        return;
    }
    p.position_ms = 0;
    if forward {
        let track = next.remove(0);
        p.duration_ms = track.duration_ms;
        p.track = Some(track);
    }
}

/// El teléfono que se pausó desde este equipo: se usa como mando.
#[derive(Debug, Default)]
pub(super) struct Held(Option<(String, Instant)>);

impl Held {
    pub fn pause(&mut self, device: String, now: Instant) {
        self.0 = Some((device, now));
    }

    fn holds(&self, device: &str, now: Instant) -> bool {
        let held = self.0.as_ref();
        held.is_some_and(|(id, at)| id == device && now.duration_since(*at) < HELD)
    }

    /// Volvió a sonar algo: la próxima pausa puede hacerse en otro sitio.
    pub fn sounding(&mut self, here: bool, now: Instant) {
        let settled = |at: Instant| here || now.duration_since(at) > SETTLE;
        if self.0.as_ref().is_some_and(|(_, at)| settled(*at)) {
            self.0 = None;
        }
    }
}

impl Hub {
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
            let now = Instant::now();
            self.outlet.resume().ask(wanted, now);
            // Pausado desde aquí: se le pide que siga él.
            let stays = self.outlet.held().holds(&id, now);
            let asked = if stays {
                self.send(&id, Message::Command { action, value })
                    .and_then(|()| match action {
                        Action::Play => Ok(()),
                        _ => self.send(
                            &id,
                            Message::Command {
                                action: Action::Play,
                                value: None,
                            },
                        ),
                    })
            } else {
                self.pull(&id)
            };
            if asked.is_ok() {
                self.expect(now);
                self.notify();
                return true;
            }
            self.outlet.resume().drop_request();
        }
        let Some(kept) = self.outlet.resume().take_kept() else {
            return false;
        };
        let (tracks, position_ms) = wanted.from(kept.tracks, kept.position_ms);
        self.adopt(kept.device, tracks, position_ms, true);
        true
    }

    /// Un teléfono dormido puede parecer conectado y no contestar.
    fn expect(self: &Arc<Self>, at: Instant) {
        let hub = self.clone();
        tokio::spawn(async move {
            tokio::time::sleep(PATIENCE).await;
            let left = hub.outlet.resume().give_up(at);
            if let Some((wanted, kept)) = left {
                let (tracks, position_ms) = wanted.from(kept.tracks, kept.position_ms);
                hub.adopt(kept.device, tracks, position_ms, true);
            }
            tokio::time::sleep(ANSWER.saturating_sub(PATIENCE)).await;
            hub.notify();
        });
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
            None if self.outlet.resume().too_late(playing) => {}
            None => self.adopt(device, tracks, position_ms, playing),
        }
    }

    pub(super) fn adopt(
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
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn skipping_while_paused_stays_paused() {
        let song = |title: &str| LinkTrack {
            title: title.to_owned(),
            ..LinkTrack::default()
        };
        let mut next = vec![song("b")];
        let mut p = Playback {
            track: Some(song("a")),
            position_ms: 9,
            ..Playback::default()
        };
        pass(&mut p, &mut next, true);
        assert_eq!((p.track.clone(), p.position_ms), (Some(song("b")), 0));
        assert!(next.is_empty() && !p.sounds());
        // Al final de la cola no cambia nada.
        pass(&mut p, &mut next, true);
        assert_eq!(p.track, Some(song("b")));
    }

    #[test]
    fn what_was_paused_from_here_goes_on_there() {
        let now = Instant::now();
        let mut held = Held::default();
        assert!(!held.holds("a", now));
        held.pause("a".to_owned(), now);
        // Un aviso atrasado de que sonaba no cuenta.
        held.sounding(false, now + SETTLE);
        assert!(held.holds("a", now + HELD / 2) && !held.holds("b", now));
        assert!(!held.holds("a", now + HELD));
        held.sounding(false, now + SETTLE * 2);
        assert!(!held.holds("a", now + SETTLE * 2));
        held.pause("a".to_owned(), now);
        held.sounding(true, now);
        assert!(!held.holds("a", now));
    }
}
