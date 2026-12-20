use crate::app::v5;
use crate::error::{AppError, AppResult};

#[tauri::command]
pub async fn v5_installed() -> bool {
    v5::uninstaller().is_some()
}

/// Abre el desinstalador de la versión 5, que pide su propia confirmación.
#[tauri::command]
pub async fn v5_uninstall() -> AppResult<()> {
    let file = v5::uninstaller().ok_or(AppError::InvalidInput("no está instalada"))?;
    std::process::Command::new(file).spawn()?;
    Ok(())
}
