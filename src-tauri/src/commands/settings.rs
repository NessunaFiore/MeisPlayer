use tauri::{AppHandle, Emitter, State};

use crate::app::AppState;
use crate::error::{AppError, AppResult};
use crate::model::{Settings, SettingsPatch, Skin};

#[tauri::command]
pub async fn settings_get(state: State<'_, AppState>) -> AppResult<Settings> {
    state.db.call(crate::settings::load).await
}

#[tauri::command]
pub async fn settings_patch(
    app: AppHandle,
    state: State<'_, AppState>,
    patch: SettingsPatch,
) -> AppResult<Settings> {
    let saved = state
        .db
        .call(move |connection| crate::settings::patch(connection, patch))
        .await?;
    state.settings_changed(&saved).await?;
    crate::integrations::settings_changed(&app, &saved);
    app.emit("settings://changed", &saved)
        .map_err(|error| AppError::Internal(error.to_string()))?;
    Ok(saved)
}

/// Guarda la apariencia y reabre la app con la ventana que le corresponde.
#[tauri::command]
pub async fn app_set_skin(app: AppHandle, state: State<'_, AppState>, skin: Skin) -> AppResult<()> {
    let patch = SettingsPatch {
        skin: Some(skin),
        ..SettingsPatch::default()
    };
    state
        .db
        .call(move |connection| crate::settings::patch(connection, patch))
        .await?;
    app.request_restart();
    Ok(())
}
