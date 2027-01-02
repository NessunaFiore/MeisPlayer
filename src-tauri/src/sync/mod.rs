//! Sincronización entre equipos. Un grupo comparte un secreto; el servidor solo ve datos cifrados.

mod apply;
mod client;
mod engine;
mod group;
mod keys;
mod local;
mod offer;
mod pack;
mod round;
mod seen;
mod state;

pub use engine::{Engine, ResumeOffer, SyncStatus};
pub use group::Group;
pub use local::forget_history;
