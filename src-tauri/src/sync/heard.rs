//! What the player holds, as another device would continue it.

use crate::model::Track;
use crate::player::Controller;

/// Songs carried to continue elsewhere.
const AHEAD: usize = 50;

pub fn playing(controller: &Controller) -> Option<(Vec<Track>, u32)> {
    if !controller.started() {
        return None;
    }
    let current = controller.state().item?;
    let queue = controller.snapshot();
    let after = queue
        .upcoming_ids
        .iter()
        .filter_map(|id| queue.items.iter().find(|i| i.item_id == *id));
    let tracks = std::iter::once(&current).chain(after).take(AHEAD);
    Some((
        tracks.map(|i| i.track.clone()).collect(),
        controller.position().0,
    ))
}
