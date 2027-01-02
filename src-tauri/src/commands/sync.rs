//! Comandos de la sincronización entre equipos.

use std::time::Duration;

use tauri::{AppHandle, Emitter, Manager, State};

use crate::app::AppState;
use crate::error::{AppError, AppResult};
use crate::sync::{ResumeOffer, SyncStatus};

const EVERY: Duration = Duration::from_secs(60);

fn told(app: &AppHandle, event: &str, payload: impl serde::Serialize + Clone) -> AppResult<()> {
    app.emit(event, payload)
        .map_err(|error| AppError::Internal(error.to_string()))
}

/// A round, applying what it brought to the running app.
async fn round(app: &AppHandle) -> AppResult<()> {
    let state = app.state::<AppState>();
    let done = state.sync.run().await;
    let (changed, settings) = match done {
        Ok(Some(found)) => found,
        Ok(None) => return Ok(()),
        Err(error) => {
            told(app, "sync://changed", false)?;
            return Err(error);
        }
    };
    let mut applied = Ok(());
    if state.sync.settings.needs(!settings.is_empty()) {
        applied = apply_settings(app, &state).await;
        if applied.is_ok() {
            state.sync.settings.done();
        }
    }
    told(app, "sync://changed", changed)?;
    applied
}

/// The values are already saved; this makes the running app use them.
async fn apply_settings(app: &AppHandle, state: &AppState) -> AppResult<()> {
    let saved = state.db.call(crate::settings::load).await?;
    state.settings_changed(&saved).await?;
    crate::integrations::settings_changed(app, &saved);
    told(app, "settings://changed", &saved)
}

/// Keeps this device up to date while the app runs.
pub async fn keep_synced(app: AppHandle) {
    tokio::time::sleep(Duration::from_secs(5)).await;
    loop {
        if let Err(error) = round(&app).await {
            tracing::warn!(code = error.code(), "could not sync");
        }
        tokio::time::sleep(EVERY).await;
    }
}

#[tauri::command]
pub async fn sync_status(state: State<'_, AppState>) -> AppResult<SyncStatus> {
    Ok(state.sync.status())
}

#[tauri::command]
pub async fn sync_now(app: AppHandle) -> AppResult<()> {
    round(&app).await
}

#[tauri::command]
pub async fn sync_create(app: AppHandle, state: State<'_, AppState>) -> AppResult<()> {
    state.sync.create().await?;
    tauri::async_runtime::spawn(async move { round(&app).await });
    Ok(())
}

#[tauri::command]
pub async fn sync_join(app: AppHandle, state: State<'_, AppState>, link: String) -> AppResult<()> {
    state.sync.join(&link).await?;
    tauri::async_runtime::spawn(async move { round(&app).await });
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
    state.sync.leave().await
}

#[tauri::command]
pub async fn sync_offer(state: State<'_, AppState>) -> AppResult<Option<ResumeOffer>> {
    Ok(state.sync.offer())
}

#[tauri::command]
pub async fn sync_answer(state: State<'_, AppState>, play: bool) -> AppResult<()> {
    state.sync.answer(play).await
}
