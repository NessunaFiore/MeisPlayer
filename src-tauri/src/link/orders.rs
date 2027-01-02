//! Lo que un dispositivo le pide al otro: controlar, pasar la música o seguirla aquí.

use std::sync::Arc;
use std::time::Instant;

use super::connection::clock;
use super::hub::Hub;
use super::protocol::{Action, LinkTrack, Message, Playback, WrappedSyncEntry};
use super::tracks::outgoing;
use crate::error::{AppError, AppResult};
use crate::model::{PlayerStatus, RepeatMode};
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
            } => self.received(device.to_owned(), tracks, position_ms, playing),
            Message::Refused => {
                if self.outlet.handed() {
                    self.player.apply(Controller::play);
                } else {
                    self.forget_heard(device);
                }
                self.sink.emit("link://refused", serde_json::Value::Null);
            }
            Message::Enqueue { tracks } => {
                let hub = self.clone();
                tokio::spawn(async move {
                    let found = hub.finder.resolve(tracks).await.unwrap_or_default();
                    hub.player.apply(|c| c.edit(|q| q.play_next(found)));
                });
            }
            message @ (Message::ListIndex { .. }
            | Message::ListTracks { .. }
            | Message::ListApplied { .. }) => self.sync.push(device, message),
            Message::ListWant { .. }
            | Message::ListPatch { .. }
            | Message::ListDrop { .. }
            | Message::Hello { .. }
            | Message::Ping
            | Message::State { .. }
            | Message::Upcoming { .. }
            | Message::WrappedSync { .. }
            | Message::Mailbox { .. }
            | Message::OpenWrapped { .. } => {}
        }
    }

    /// La primera suena en cuanto se encuentra; las demás se añaden detrás al ir apareciendo.
    pub(super) async fn take(
        &self,
        device: &str,
        mut tracks: Vec<LinkTrack>,
        position_ms: u32,
        playing: bool,
        turn: u32,
    ) {
        let rest = tracks.split_off(tracks.len().min(1));
        let mut first = self.finder.resolve(tracks).await.unwrap_or_default();
        let found = !first.is_empty();
        if found && self.outlet.is(turn) {
            self.outlet.heard_here(clock());
            let track = std::mem::take(&mut first);
            self.player
                .apply(|c| c.take_over(track, position_ms, playing));
        }
        let mark = self.player.read(|c| c.state().item.map(|i| i.item_id));
        let more = self.finder.resolve(rest).await.unwrap_or_default();
        if !self.outlet.is(turn) {
            return;
        }
        match (found, more.is_empty()) {
            (true, true) => {}
            // Si entretanto se eligió otra cosa, esta cola ya no es la suya.
            (true, false) => self.player.apply(|c| {
                let queue = c.snapshot().items;
                if queue.iter().any(|i| Some(&i.item_id) == mark.as_ref()) {
                    c.edit(|q| q.add(more))
                } else {
                    Vec::new()
                }
            }),
            (false, false) => self.player.apply(|c| c.take_over(more, 0, playing)),
            (false, true) => {
                if playing {
                    self.sink.emit("link://refused", serde_json::Value::Null);
                }
                self.outlet.resume().drop_request();
                drop(self.send(device, Message::Refused));
                self.notify();
            }
        }
    }

    fn act(&self, action: Action, value: f64) {
        let whole = value.clamp(0.0, f64::from(u32::MAX)) as u32;
        self.player.apply(|c| match action {
            Action::Play => c.play(),
            Action::Pause => c.pause(),
            Action::Next => c.pass(true),
            Action::Previous => c.pass(false),
            Action::Seek => c.seek(whole),
            Action::Volume => c.set_volume(value as f32),
            Action::Jump => {
                let id = c.snapshot().upcoming_ids.get(whole as usize).cloned();
                id.map(|id| c.jump(&id)).unwrap_or_default()
            }
            Action::Remove => {
                let id = c.snapshot().upcoming_ids.get(whole as usize).cloned();
                id.map(|id| {
                    c.edit(|q| {
                        q.remove(&id);
                    })
                })
                .unwrap_or_default()
            }
            Action::Shuffle => {
                let next = !c.playlist.shuffle();
                c.edit(|q| q.set_shuffle(next))
            }
            Action::Repeat => {
                let next = match c.playlist.repeat() {
                    RepeatMode::Off => RepeatMode::All,
                    RepeatMode::All => RepeatMode::One,
                    RepeatMode::One => RepeatMode::Off,
                };
                c.edit(|q| q.set_repeat(next))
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
        // Si estaba en pausa y allí no lo encuentran, sigue en pausa.
        self.outlet.hand(playing);
        self.player.apply(Controller::pause);
        Ok(())
    }

    /// Envía el resumen anual y trimestral de escuchas de la PC al teléfono recién conectado.
    pub(super) fn sync_wrapped(self: &Arc<Self>, device: String) {
        let hub = self.clone();
        tokio::spawn(async move {
            let db = hub.finder.db.clone();
            let Ok((year, month)) = db.call(crate::history::current_year_and_month).await else {
                return;
            };
            let current_q = ((month.saturating_sub(1) / 3) + 1).min(4) as u8;
            let mut periods: Vec<(i32, u8)> = vec![(year, 0), (year, current_q)];
            if current_q > 1 {
                periods.push((year, current_q - 1));
            } else if month == 1 {
                periods.push((year - 1, 0));
            }
            for (target_year, quarter) in periods {
                let Ok(rows) = db
                    .call(move |c| crate::history::year_summary(c, target_year, quarter))
                    .await
                else {
                    continue;
                };
                if rows.is_empty() {
                    continue;
                }
                let entries = rows
                    .into_iter()
                    .map(|(track, plays, duration_ms)| WrappedSyncEntry {
                        track: outgoing(&track),
                        plays,
                        duration_ms,
                    })
                    .collect();
                let _ = hub.send(
                    &device,
                    Message::WrappedSync {
                        year: target_year,
                        quarter,
                        entries,
                    },
                );
            }
        });
    }

    /// Pide a todos los teléfonos conectados abrir Wrapped.
    pub fn open_wrapped(&self, year: i32) -> usize {
        let mut inner = self.lock();
        let mut sent = 0usize;
        for link in &mut inner.links {
            if link.active() && link.open() && link.send(Message::OpenWrapped { year }) {
                sent += 1;
            }
        }
        sent
    }

    /// Mientras haya alguien conectado, le cuenta lo que cambia aquí.
    pub(super) async fn watch(self: Arc<Self>) {
        if let Err(error) = self.recall().await {
            tracing::warn!(%error, "no se sabe cuándo sonó este equipo");
        }
        loop {
            tokio::time::sleep(std::time::Duration::from_millis(300)).await;
            let moved = self.review();
            let lost = {
                let mut inner = self.lock();
                let before = inner.links.len();
                let (mut now, version) = self.player.read(|c| (playback(c), c.version()));
                now.party.clone_from(&inner.party);
                now.idle_ms = self.outlet.idle().filter(|_| !now.sounds());
                let (player, at) = (&self.player, Instant::now());
                inner.links.retain_mut(|link| {
                    link.open()
                        && !link.silent(at)
                        && (!link.active() || link.tell(&now, version, || player.read(upcoming)))
                });
                before != inner.links.len()
            };
            if lost || moved {
                self.notify();
            }
        }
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
        shuffle: controller.playlist.shuffle(),
        repeat: controller.playlist.repeat(),
        party: None,
        idle_ms: None,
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
