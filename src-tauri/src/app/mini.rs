//! Ventana flotante: pequeña, translúcida y siempre encima.

use tauri::{AppHandle, LogicalSize, Manager, WebviewWindowBuilder};

pub const LABEL: &str = "mini";
/// Lo justo para la portada, la barra y todos los botones sin apretarlos.
const SIZE: (f64, f64) = (284.0, 178.0);

pub fn open(app: &AppHandle) -> tauri::Result<()> {
    if app.get_webview_window(LABEL).is_none() {
        let Some(base) = app.config().app.windows.first() else {
            return Ok(());
        };
        let mut config = base.clone();
        config.label = LABEL.to_owned();
        (config.width, config.height) = SIZE;
        (config.min_width, config.min_height) = (Some(SIZE.0), Some(SIZE.1));
        config.max_width = Some(SIZE.0);
        config.center = false;
        config.decorations = false;
        config.transparent = true;
        config.shadow = false;
        config.always_on_top = true;
        config.maximizable = false;
        config.background_color = None;
        let window = WebviewWindowBuilder::from_config(app, &config)?.build()?;
        // Recuerda dónde estaba, pero siempre se abre pequeña y dentro de pantalla.
        window.set_size(LogicalSize::new(SIZE.0, SIZE.1))?;
        super::window::ensure_visible(&window);
    }
    if let Some(main) = app.get_webview_window("main") {
        main.hide()?;
    }
    Ok(())
}

/// Vuelve a la ventana principal; la flotante se destruye.
pub fn close(app: &AppHandle) -> tauri::Result<()> {
    super::window::focus(app);
    if let Some(mini) = app.get_webview_window(LABEL) {
        mini.close()?;
    }
    Ok(())
}
