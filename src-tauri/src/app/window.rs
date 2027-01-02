//! La ventana principal se crea según la apariencia elegida.

use tauri::{App, LogicalSize, Manager, WebviewWindow, WebviewWindowBuilder};

use crate::model::Skin;

/// Los temas con aspecto propio usan otra etiqueta para recordar su posición aparte.
pub const LABELS: [&str; 2] = ["main", "vinyl"];

/// Medida de la ventana sin marco de cada tema; la normal usa la de la configuración.
const fn frameless(skin: Skin) -> Option<(f64, f64)> {
    match skin {
        Skin::Standard => None,
        Skin::Vinyl => Some((680.0, 498.0)),
        Skin::Cd => Some((944.0, 556.0)),
    }
}

/// Área mínima visible que debe quedar dentro de algún monitor conectado.
const MIN_VISIBLE_W: i64 = 80;
const MIN_VISIBLE_H: i64 = 40;

pub fn open(app: &App, skin: Skin) -> tauri::Result<()> {
    let Some(base) = app.config().app.windows.first() else {
        return Ok(());
    };
    let mut config = base.clone();
    if let Some(size) = frameless(skin) {
        config.label = LABELS[1].to_owned();
        (config.width, config.height) = size;
        config.min_width = None;
        config.min_height = None;
        config.decorations = false;
        config.transparent = true;
        config.shadow = false;
        config.resizable = false;
        config.maximizable = false;
        config.background_color = None;
    }
    let window = WebviewWindowBuilder::from_config(app.handle(), &config)?
        .title(crate::channel::NAME)
        .build()?;
    // Los temas comparten el recuerdo de la ventana: de él solo vale la posición.
    // Con el tamaño que dejó otro tema, los botones podían quedar fuera.
    if let Some((width, height)) = frameless(skin) {
        window.set_size(LogicalSize::new(width, height))?;
    }
    ensure_visible(&window);
    Ok(())
}

/// Si la ventana quedó en un monitor que se desconectó, la devuelve al monitor principal.
pub fn ensure_visible(window: &WebviewWindow) {
    let Ok(pos) = window.outer_position() else {
        return;
    };
    let Ok(size) = window.outer_size() else {
        return;
    };
    let Ok(monitors) = window.available_monitors() else {
        return;
    };
    if monitors.is_empty() {
        return;
    }
    let rects: Vec<(i32, i32, u32, u32)> = monitors
        .iter()
        .map(|m| {
            let p = m.position();
            let s = m.size();
            (p.x, p.y, s.width, s.height)
        })
        .collect();
    if !is_on_screen((pos.x, pos.y, size.width, size.height), &rects) {
        if let Err(error) = window.center() {
            tracing::warn!(%error, "no se pudo centrar la ventana fuera de pantalla");
        }
    }
}

fn is_on_screen(win: (i32, i32, u32, u32), monitors: &[(i32, i32, u32, u32)]) -> bool {
    let (wx, wy, ww, wh) = (
        i64::from(win.0),
        i64::from(win.1),
        i64::from(win.2),
        i64::from(win.3),
    );
    let need_w = MIN_VISIBLE_W.min(ww).max(1);
    let need_h = MIN_VISIBLE_H.min(wh).max(1);
    monitors.iter().any(|&(mx, my, mw, mh)| {
        let (mx, my, mw, mh) = (i64::from(mx), i64::from(my), i64::from(mw), i64::from(mh));
        let overlap_w = (wx + ww).min(mx + mw) - wx.max(mx);
        let overlap_h = (wy + wh).min(my + mh) - wy.max(my);
        overlap_w >= need_w && overlap_h >= need_h
    })
}

pub fn focus(app: &tauri::AppHandle) {
    let Some(window) = LABELS
        .iter()
        .find_map(|label| app.get_webview_window(label))
    else {
        return;
    };
    ensure_visible(&window);
    let restored = window
        .unminimize()
        .and_then(|()| window.show())
        .and_then(|()| window.set_focus());
    if let Err(error) = restored {
        tracing::warn!(%error, "no se pudo enfocar la ventana principal");
    }
}

#[cfg(test)]
mod tests {
    use super::is_on_screen;

    #[test]
    fn detects_window_stranded_on_disconnected_monitor() {
        let primary = [(0, 0, 1920, 1080)];
        let dual = [(0, 0, 1920, 1080), (1920, 0, 1920, 1080)];
        let on_second = (2100, 120, 1280, 800);
        assert!(is_on_screen(on_second, &dual));
        assert!(!is_on_screen(on_second, &primary));
        assert!(is_on_screen((100, 100, 1280, 800), &primary));
    }
}
