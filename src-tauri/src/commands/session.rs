use std::path::PathBuf;

use tauri::{AppHandle, State};

use crate::app::{refresh_account, AppState};
use crate::error::AppResult;
use crate::model::Profile;
use crate::session::{Browser, SessionStatus};

#[tauri::command]
pub async fn session_status(state: State<'_, AppState>) -> AppResult<SessionStatus> {
    Ok(state.session.status())
}

#[tauri::command]
pub async fn session_login_open(app: AppHandle, state: State<'_, AppState>) -> AppResult<()> {
    crate::app::login::open(app, state.session.clone()).await
}

#[tauri::command]
pub async fn session_import_file(
    app: AppHandle,
    state: State<'_, AppState>,
    path: PathBuf,
) -> AppResult<()> {
    state.session.import_file(&path)?;
    refresh_account(&app).await;
    Ok(())
}

#[tauri::command]
pub async fn session_import_browser(
    app: AppHandle,
    state: State<'_, AppState>,
    browser: Browser,
) -> AppResult<()> {
    state.session.import_browser(browser).await?;
    refresh_account(&app).await;
    Ok(())
}

#[tauri::command]
pub async fn session_import_v5(app: AppHandle, state: State<'_, AppState>) -> AppResult<()> {
    state.session.import_v5()?;
    refresh_account(&app).await;
    Ok(())
}

/// Comprueba contra el origen que las cookies siguen sirviendo.
#[tauri::command]
pub async fn session_validate(state: State<'_, AppState>) -> AppResult<SessionStatus> {
    if state.session.status().connected {
        state.session.retry();
        match state.innertube.account().await? {
            Some((name, photo)) => state.session.set_account(name, photo)?,
            None => state.session.mark_expired(),
        }
    }
    Ok(state.session.status())
}

#[tauri::command]
pub async fn session_logout(state: State<'_, AppState>) -> AppResult<()> {
    state.session.sign_out()?;
    let profile = crate::paths::DataDir::resolve()?.login_profile();
    if profile.exists() {
        if let Err(error) = tokio::fs::remove_dir_all(profile).await {
            tracing::warn!(%error, "no se pudo borrar el perfil de inicio de sesión");
        }
    }
    Ok(())
}

#[tauri::command]
pub async fn session_profiles(state: State<'_, AppState>) -> AppResult<Vec<Profile>> {
    state.innertube.profiles().await
}

#[tauri::command]
pub async fn session_select_profile(
    app: AppHandle,
    state: State<'_, AppState>,
    id: String,
) -> AppResult<()> {
    state.session.select_profile(id)?;
    refresh_account(&app).await;
    Ok(())
}
