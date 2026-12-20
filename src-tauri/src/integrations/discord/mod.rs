//! Presencia en Discord, en su propio hilo: la tubería bloquea.

mod activity;
mod cover;
mod ipc;
mod worker;

pub use worker::{start, Message};
