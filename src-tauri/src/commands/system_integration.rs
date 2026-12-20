use crate::error::AppResult;
use crate::integrations::autostart;

#[tauri::command]
pub async fn autostart_get() -> bool {
    autostart::enabled()
}

#[tauri::command]
pub async fn autostart_set(enabled: bool) -> AppResult<()> {
    autostart::set(enabled)
}
