//! Vinculación con el teléfono por la red local, sin servidores externos.
//!
//! El PC escucha y el teléfono se conecta: recibe por una respuesta que no termina y envía
//! con peticiones sueltas. Todo mensaje va cifrado con la clave que se acuerda al emparejar.

mod bring;
mod connection;
pub(crate) mod crypto;
mod discovery;
mod hub;
mod mailbox;
mod orders;
mod outlet;
mod pairing;
mod protocol;
pub(crate) mod qr;
mod relay;
mod resume;
mod server;
mod status;
mod store;
mod sync;
mod tracks;

pub use discovery::local_address;
pub use hub::Hub;
pub use pairing::random_code;
pub use protocol::Action;
pub use protocol::LinkTrack;
pub use qr::web as web_qr;
pub use status::LinkStatus;
pub use sync::{forget, ListSync};
pub use tracks::{outgoing, Finder};
