//! Sincronización entre equipos. Un grupo comparte un secreto; el servidor solo ve datos cifrados.

mod apply;
mod capture;
#[cfg(test)]
mod clash_tests;
mod client;
#[cfg(test)]
mod day_tests;
mod engine;
mod group;
mod heard;
mod keys;
mod local;
mod offer;
mod pack;
mod round;
mod seen;
mod stamp;
mod state;
#[cfg(test)]
mod testing;
mod twins;
mod view;
mod watch;

pub use engine::Engine;
pub use group::Group;
pub use local::{forget_history, Outcome};
pub use view::{ResumeOffer, SyncConflict, SyncStatus};
