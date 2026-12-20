//! Ventana flotante: pequeña, translúcida y siempre encima.

use tauri::{AppHandle, Manager, WebviewWindowBuilder};

pub const LABEL: &str = "mini";

pub fn open(app: &AppHandle) -> tauri::Result<()> {
    if app.get_webview_window(LABEL).is_none() {
        let Some(base) = app.config().app.windows.first() else {
            return Ok(());
        };
        let mut config = base.clone();
        config.label = LABEL.to_owned();
        (config.width, config.height) = (350.0, 195.0);
        (config.min_width, config.min_height) = (Some(280.0), Some(165.0));
        config.center = false;
        config.decorations = false;
        config.transparent = true;
        config.shadow = false;
        config.always_on_top = true;
        config.maximizable = false;
        config.background_color = None;
        WebviewWindowBuilder::from_config(app, &config)?.build()?;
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
