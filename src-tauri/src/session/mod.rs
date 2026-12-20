//! Sesión de YouTube. Solo este módulo lee o escribe credenciales.

mod cookie_file;
mod cookies;
mod import;
mod manager;
mod sapisid;
pub(crate) mod vault;

pub use cookies::{Cookie, Jar};
pub use import::Browser;
pub use manager::{SessionManager, SessionStatus};
