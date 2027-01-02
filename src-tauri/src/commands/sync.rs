//! Comandos de la sincronización entre equipos.

use std::time::Duration;

use tauri::{AppHandle, Emitter, Manager, State};

use crate::app::AppState;
use crate::error::{AppError, AppResult};
use crate::sync::{Outcome, ResumeOffer, SyncConflict, SyncStatus};

/// How often this device looks at itself. It does not touch the network.
const LOOK: Duration = Duration::from_secs(3);
/// Closing does not wait longer than this for the server.
const GOODBYE: Duration = Duration::from_secs(4);

fn told(app: &AppHandle, event: &str, payload: impl serde::Serialize + Clone) -> AppResult<()> {
    app.emit(event, payload)
        .map_err(|error| AppError::Internal(error.to_string()))
}

/// A round, applying what it brought to the running app.
async fn round(app: &AppHandle, asked: bool) -> AppResult<()> {
    let state = app.state::<AppState>();
    match state.sync.run(asked).await {
        Ok(Some(outcome)) => arrived(app, &state, outcome).await,
        Ok(None) => Ok(()),
        Err(error) => {
            told(app, "sync://changed", false)?;
            Err(error)
        }
    }
}

async fn arrived(app: &AppHandle, state: &AppState, outcome: Outcome) -> AppResult<()> {
    // The group may have changed its key, or this device may be out of it.
    state.link.set_mailbox(state.sync.link().ok());
    let mut applied = Ok(());
    if state.sync.settings.needs(!outcome.settings.is_empty()) {
        applied = apply_settings(app, state).await;
        if applied.is_ok() {
            state.sync.settings.done();
        }
    }
    told(app, "sync://changed", outcome.changed)?;
    applied
}

/// The values are already saved; this makes the running app use them.
async fn apply_settings(app: &AppHandle, state: &AppState) -> AppResult<()> {
    let saved = state.db.call(crate::settings::load).await?;
    state.settings_changed(&saved).await?;
    crate::integrations::settings_changed(app, &saved);
    told(app, "settings://changed", &saved)
}

/// On opening, and then only when something here asks for it.
pub async fn keep_synced(app: AppHandle) {
    tokio::time::sleep(Duration::from_secs(2)).await;
    let mut opening = true;
    let mut due = app.state::<AppState>().sync.begin().await.unwrap_or(true);
    loop {
        if due {
            // Opening the app is something the user did.
            if let Err(error) = round(&app, std::mem::take(&mut opening)).await {
                tracing::warn!(code = error.code(), "could not sync");
            }
        }
        tokio::time::sleep(LOOK).await;
        due = app.state::<AppState>().sync.due().await.unwrap_or(false);
    }
}

pub fn window_opened(app: &AppHandle) {
    let Some(state) = app.try_state::<AppState>() else {
        return;
    };
    if state.sync.opened() {
        let app = app.clone();
        tauri::async_runtime::spawn(async move { round(&app, false).await });
    }
}

pub async fn before_closing(state: &AppState) {
    let leave = async {
        if state.sync.unsent().await {
            if let Err(error) = state.sync.run(true).await {
                tracing::warn!(code = error.code(), "could not sync before closing");
            }
        }
    };
    if tokio::time::timeout(GOODBYE, leave).await.is_err() {
        tracing::warn!("closing without waiting for the sync");
    }
}

#[tauri::command]
pub async fn sync_status(state: State<'_, AppState>) -> AppResult<SyncStatus> {
    Ok(state.sync.status())
}

#[tauri::command]
pub async fn sync_now(app: AppHandle) -> AppResult<()> {
    round(&app, true).await
}

#[tauri::command]
pub async fn sync_create(app: AppHandle, state: State<'_, AppState>) -> AppResult<()> {
    state.sync.create().await?;
    state.link.set_mailbox(state.sync.link().ok());
    tauri::async_runtime::spawn(async move { round(&app, true).await });
    Ok(())
}

#[tauri::command]
pub async fn sync_join(app: AppHandle, state: State<'_, AppState>, link: String) -> AppResult<()> {
    state.sync.join(&link).await?;
    state.link.set_mailbox(state.sync.link().ok());
    tauri::async_runtime::spawn(async move { round(&app, true).await });
    Ok(())
}

/// El enlace es el secreto del grupo: solo se entrega cuando se pide.
#[tauri::command]
pub async fn sync_link(state: State<'_, AppState>) -> AppResult<String> {
    state.sync.link()
}

/// The same secret as a QR, for the phone.
#[tauri::command]
pub async fn sync_qr(state: State<'_, AppState>) -> AppResult<Vec<String>> {
    crate::link::qr::web(&state.sync.link()?)
        .ok_or_else(|| AppError::Internal("the link does not fit in a QR".to_owned()))
}

#[tauri::command]
pub async fn sync_leave(state: State<'_, AppState>) -> AppResult<()> {
    state.sync.leave().await?;
    state.link.set_mailbox(None);
    Ok(())
}

#[tauri::command]
pub async fn sync_offer(state: State<'_, AppState>) -> AppResult<Option<ResumeOffer>> {
    Ok(state.sync.offer())
}

#[tauri::command]
pub async fn sync_answer(state: State<'_, AppState>, play: bool) -> AppResult<()> {
    state.sync.answer(play).await
}

#[tauri::command]
pub async fn sync_conflicts(state: State<'_, AppState>) -> AppResult<Vec<SyncConflict>> {
    state.sync.conflicts().await
}

/// `option`: 0 is the recommended one. Travels with the next sync, like any other change.
#[tauri::command]
pub async fn sync_choose(
    app: AppHandle,
    state: State<'_, AppState>,
    conflict: String,
    option: usize,
) -> AppResult<()> {
    let outcome = state.sync.choose(conflict, option).await?;
    arrived(&app, &state, outcome).await
}
