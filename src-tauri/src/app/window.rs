//! La ventana principal se crea según la apariencia elegida.

use tauri::window::{Effect, EffectsBuilder};
use tauri::{App, Manager, WebviewWindowBuilder};

use crate::model::Skin;

/// La apariencia vinilo usa otra etiqueta para recordar su posición aparte.
pub const LABELS: [&str; 2] = ["main", "vinyl"];
const VINYL_SIZE: (f64, f64) = (680.0, 498.0);

pub fn open(app: &App, skin: Skin) -> tauri::Result<()> {
    let Some(base) = app.config().app.windows.first() else {
        return Ok(());
    };
    let mut config = base.clone();
    if skin == Skin::Vinyl {
        config.label = LABELS[1].to_owned();
        (config.width, config.height) = VINYL_SIZE;
        config.min_width = None;
        config.min_height = None;
        config.decorations = false;
        config.transparent = true;
        config.shadow = false;
        config.resizable = false;
        config.maximizable = false;
        config.background_color = None;
    } else {
        // Transparente para poder activar el cristal sin reiniciar.
        config.transparent = true;
        config.background_color = None;
    }
    WebviewWindowBuilder::from_config(app.handle(), &config)?.build()?;
    Ok(())
}

/// Acrílico de Windows detrás de la interfaz cuando hay intensidad.
pub fn glass(app: &tauri::AppHandle, intensity: u8) {
    let Some(window) = app.get_webview_window(LABELS[0]) else {
        return;
    };
    let effects = (intensity > 0).then(|| EffectsBuilder::new().effect(Effect::Acrylic).build());
    if let Err(error) = window.set_effects(effects) {
        tracing::warn!(%error, "este Windows no admite el cristal");
    }
}

pub fn focus(app: &tauri::AppHandle) {
    let Some(window) = LABELS
        .iter()
        .find_map(|label| app.get_webview_window(label))
    else {
        return;
    };
    let restored = window
        .unminimize()
        .and_then(|()| window.show())
        .and_then(|()| window.set_focus());
    if let Err(error) = restored {
        tracing::warn!(%error, "no se pudo enfocar la ventana principal");
    }
}
