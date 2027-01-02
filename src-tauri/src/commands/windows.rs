use tauri::{AppHandle, Window};

use crate::app::{drag, mini};
use crate::error::{AppError, AppResult};

fn failed(error: tauri::Error) -> AppError {
    AppError::Internal(error.to_string())
}

// Asíncronos: crear una ventana desde un comando síncrono bloquea en Windows.
/// "Cerrar" del menú sale del todo, aunque cerrar la ventana la deje en la bandeja.
#[tauri::command]
pub async fn app_quit(app: AppHandle) {
    app.exit(0);
}

#[tauri::command]
pub async fn mini_open(app: AppHandle) -> AppResult<()> {
    mini::open(&app).map_err(failed)
}

#[tauri::command]
pub async fn mini_close(app: AppHandle) -> AppResult<()> {
    mini::close(&app).map_err(failed)
}

/// Síncrono: soltar el ratón solo funciona desde el hilo de la ventana.
#[tauri::command]
pub fn window_drag(window: Window) -> AppResult<()> {
    drag::start(&window).map_err(failed)
}
