//! Comandos de la vinculación con el teléfono.

use tauri::State;

use crate::app::AppState;
use crate::error::AppResult;
use crate::link::{forget, LinkStatus};

#[tauri::command]
pub async fn link_status(state: State<'_, AppState>) -> AppResult<LinkStatus> {
    Ok(state.link.status())
}

#[tauri::command]
pub async fn link_pair(state: State<'_, AppState>, on: bool) -> AppResult<()> {
    if on {
        return state.link.start_pairing();
    }
    state.link.stop_pairing();
    Ok(())
}

#[tauri::command]
pub async fn link_forget(state: State<'_, AppState>, device: String) -> AppResult<()> {
    state.link.forget(&device)?;
    state.db.call(move |c| forget(c, &device)).await?;
    // Quien se quita no debe poder leer lo que venga después.
    let moved = state.sync.renew(|key| state.link.sealed_mailbox(key)).await;
    state.link.set_mailbox(state.sync.link().ok());
    if let Err(error) = moved {
        tracing::warn!(
            code = error.code(),
            "el cambio de buzón no llegó al servidor"
        );
    }
    Ok(())
}

/// Seguir en el teléfono.
#[tauri::command]
pub async fn link_push(state: State<'_, AppState>, device: String) -> AppResult<()> {
    state.link.hand_over(&device)
}

/// Seguir aquí.
#[tauri::command]
pub async fn link_pull(state: State<'_, AppState>, device: String) -> AppResult<()> {
    state.link.pull(&device)
}

/// Pide al teléfono vinculado abrir Wrapped.
#[tauri::command]
pub async fn link_open_wrapped(state: State<'_, AppState>, year: i32) -> AppResult<usize> {
    Ok(state.link.open_wrapped(year))
}
