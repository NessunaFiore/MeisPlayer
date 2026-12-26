//! Party online: varias apps, cada una en su casa, comparten una cola.
//!
//! El servidor solo reparte avisos (qué se agregó, quitó, movió o pausó). Cada app busca y
//! reproduce la canción por su cuenta y calcula sola por qué minuto va.

mod follow;
mod mirror;
mod protocol;
mod room;
mod session;
mod socket;

pub use protocol::Request;
pub use room::{Me, Online, OnlineStatus};
