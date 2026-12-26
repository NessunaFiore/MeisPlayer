//! Lo que un dispositivo le pide al otro: controlar, pasar la música o seguirla aquí.

use std::sync::Arc;

use super::hub::Hub;
use super::protocol::{Action, LinkTrack, Message, Playback};
use super::tracks::outgoing;
use crate::error::{AppError, AppResult};
use crate::model::PlayerStatus;
use crate::player::Controller;

const UPCOMING: usize = 60;

impl Hub {
    pub(super) fn obey(self: &Arc<Self>, device: &str, message: Message) {
        match message {
            Message::Command { action, value } => self.act(action, value.unwrap_or_default()),
            Message::Pull => {
                if let Err(error) = self.hand_over(device) {
                    tracing::warn!(%error, "no se pudo pasar la música");
                }
            }
            Message::Transfer {
                tracks,
                position_ms,
                playing,
            } => {
                let (hub, device) = (self.clone(), device.to_owned());
                tokio::spawn(async move {
                    let found = hub.finder.resolve(tracks).await.unwrap_or_default();
                    if found.is_empty() {
                        let _ = hub.send(&device, Message::Refused);
                        return;
                    }
                    hub.player
                        .apply(|c| c.take_over(found, position_ms, playing));
                });
            }
            Message::Refused => {
                self.player.apply(Controller::play);
                self.sink.emit("link://refused", serde_json::Value::Null);
            }
            Message::Hello { .. }
            | Message::Ping
            | Message::State { .. }
            | Message::Upcoming { .. } => {}
        }
    }

    fn act(&self, action: Action, value: f64) {
        let whole = value.clamp(0.0, f64::from(u32::MAX)) as u32;
        self.player.apply(|c| match action {
            Action::Play => c.play(),
            Action::Pause => c.pause(),
            Action::Next => c.next(),
            Action::Previous => c.previous(),
            Action::Seek => c.seek(whole),
            Action::Volume => c.set_volume(value as f32),
            Action::Jump => {
                let id = c.snapshot().upcoming_ids.get(whole as usize).cloned();
                id.map(|id| c.jump(&id)).unwrap_or_default()
            }
        });
    }

    pub fn send(&self, device: &str, message: Message) -> AppResult<()> {
        let mut inner = self.lock();
        let sent = inner
            .links
            .iter_mut()
            .find(|l| l.device == device && l.active())
            .is_some_and(|l| l.send(message));
        sent.then_some(()).ok_or(AppError::NotFound)
    }

    pub fn command(&self, device: &str, action: Action, value: Option<f64>) -> AppResult<()> {
        self.send(device, Message::Command { action, value })
    }

    /// Pide al teléfono que pase aquí lo que tiene puesto.
    pub fn pull(&self, device: &str) -> AppResult<()> {
        self.send(device, Message::Pull)
    }

    /// Pasa al teléfono lo que suena aquí y se calla.
    pub fn hand_over(&self, device: &str) -> AppResult<()> {
        let (state, next) = self.player.read(|c| (c.state(), upcoming(c)));
        let current = state.item.as_ref().ok_or(AppError::NotFound)?;
        let mut tracks = vec![outgoing(&current.track)];
        tracks.extend(next);
        let playing = matches!(state.status, PlayerStatus::Playing | PlayerStatus::Loading);
        self.send(
            device,
            Message::Transfer {
                tracks,
                position_ms: state.position_ms,
                playing,
            },
        )?;
        self.player.apply(Controller::pause);
        Ok(())
    }
}

pub(super) fn playback(controller: &Controller) -> Playback {
    let state = controller.state();
    Playback {
        track: state.item.map(|item| outgoing(&item.track)),
        playing: state.status == PlayerStatus::Playing,
        loading: state.status == PlayerStatus::Loading,
        position_ms: state.position_ms,
        duration_ms: state.duration_ms,
        volume: if state.muted { 0.0 } else { state.volume },
        party: None,
    }
}

pub(super) fn upcoming(controller: &Controller) -> Vec<LinkTrack> {
    let queue = controller.snapshot();
    queue
        .upcoming_ids
        .iter()
        .take(UPCOMING)
        .filter_map(|id| queue.items.iter().find(|item| &item.item_id == id))
        .map(|item| outgoing(&item.track))
        .collect()
}
