//! Iniciar con Windows: una entrada `Run` del usuario.

use windows::core::{w, PCWSTR};
use windows::Win32::System::Registry::{
    RegDeleteKeyValueW, RegGetValueW, RegSetKeyValueW, HKEY_CURRENT_USER, REG_SZ, RRF_RT_REG_SZ,
};

use crate::error::{AppError, AppResult};

const KEY: PCWSTR = w!("Software\\Microsoft\\Windows\\CurrentVersion\\Run");
const NAME: PCWSTR = if crate::channel::BETA {
    w!("MeisPlayer Beta")
} else {
    w!("MeisPlayer")
};

pub fn enabled() -> bool {
    // SAFETY: solo se pregunta si el valor existe; no se pasan búferes.
    unsafe {
        RegGetValueW(
            HKEY_CURRENT_USER,
            KEY,
            NAME,
            RRF_RT_REG_SZ,
            None,
            None,
            None,
        )
        .is_ok()
    }
}

pub fn set(on: bool) -> AppResult<()> {
    if !on {
        // SAFETY: cadenas constantes terminadas en cero.
        let _ = unsafe { RegDeleteKeyValueW(HKEY_CURRENT_USER, KEY, NAME) };
        return Ok(());
    }
    let command = format!("\"{}\"", std::env::current_exe()?.display());
    let wide: Vec<u16> = command.encode_utf16().chain([0]).collect();
    let bytes = u32::try_from(wide.len() * 2).map_err(|_| AppError::InvalidInput("ruta"))?;
    // SAFETY: `wide` vive durante la llamada y `bytes` es su tamaño exacto.
    unsafe {
        RegSetKeyValueW(
            HKEY_CURRENT_USER,
            KEY,
            NAME,
            REG_SZ.0,
            Some(wide.as_ptr().cast()),
            bytes,
        )
    }
    .ok()
    .map_err(|error| AppError::Internal(error.to_string()))
}
