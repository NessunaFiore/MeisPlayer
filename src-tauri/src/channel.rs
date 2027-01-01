//! Versión normal o beta. Se decide al compilar, y todo lo que se comparte en Windows
//! (datos, inicio automático, puertos, actualizaciones) se separa a partir de aquí.

pub const BETA: bool = option_env!("MEIS_BETA").is_some();

pub const NAME: &str = if BETA {
    "MeisPlayer Beta"
} else {
    "MeisPlayer"
};

/// Puertos de vinculación propios, para que las dos puedan estar abiertas a la vez.
pub const PORT_SHIFT: u16 = if BETA { 10 } else { 0 };
