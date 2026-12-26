//! Party local: los invitados de la misma red abren una página que sirve este equipo.
//!
//! No interviene ningún servidor externo. La dirección lleva una clave al azar que cambia en
//! cada party; quien no la tenga no obtiene nada.

mod host;
mod room;
mod server;

pub use host::{Party, PartyStatus};
