//! Icono junto al reloj: reproducción, descargas y salida.

use tauri::menu::{Menu, MenuItem, PredefinedMenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{AppHandle, Manager};

use super::texts::Texts;
use crate::app::{window, AppState};
use crate::player::Controller;

const ID: &str = "meis";

fn menu(app: &AppHandle, t: &Texts) -> tauri::Result<Menu<tauri::Wry>> {
    let item = |id: &str, text: &str| MenuItem::with_id(app, id, text, true, None::<&str>);
    Menu::with_items(
        app,
        &[
            &item("show", t.show)?,
            &PredefinedMenuItem::separator(app)?,
            &item("toggle", t.toggle)?,
            &item("next", t.next)?,
            &item("previous", t.previous)?,
            &PredefinedMenuItem::separator(app)?,
            &item("pause", t.pause_download)?,
            &item("resume", t.resume_download)?,
            &PredefinedMenuItem::separator(app)?,
            &item("exit", t.exit)?,
        ],
    )
}

async fn chosen(app: AppHandle, id: String) {
    let state = app.state::<AppState>();
    let done = match id.as_str() {
        "show" => return window::focus(&app),
        "exit" => return app.exit(0),
        "toggle" => return state.player.apply(Controller::toggle),
        "next" => return state.player.apply(Controller::next),
        "previous" => return state.player.apply(Controller::previous),
        "pause" => state.downloads.pause().await,
        "resume" => state.downloads.unpause().await,
        _ => return,
    };
    if let Err(error) = done {
        tracing::warn!(code = error.code(), "no se pudo cambiar la descarga");
    }
}

pub fn create(app: &AppHandle, t: &Texts) -> tauri::Result<()> {
    let mut builder = TrayIconBuilder::with_id(ID)
        .menu(&menu(app, t)?)
        .tooltip(crate::channel::NAME)
        .show_menu_on_left_click(false)
        .on_menu_event(|app, event| {
            // Fuera del hilo de la interfaz: el reproductor necesita tokio.
            tauri::async_runtime::spawn(chosen(app.clone(), event.id().0.clone()));
        })
        .on_tray_icon_event(|tray, event| {
            if let TrayIconEvent::Click {
                button: MouseButton::Left,
                button_state: MouseButtonState::Up,
                ..
            } = event
            {
                window::focus(tray.app_handle());
            }
        });
    if let Some(icon) = app.default_window_icon() {
        builder = builder.icon(icon.clone());
    }
    builder.build(app)?;
    Ok(())
}

pub fn relabel(app: &AppHandle, t: &Texts) {
    let Some(tray) = app.tray_by_id(ID) else {
        return;
    };
    if let Err(error) = menu(app, t).and_then(|menu| tray.set_menu(Some(menu))) {
        tracing::warn!(%error, "no se pudo traducir el menú de la bandeja");
    }
}

pub fn tooltip(app: &AppHandle, text: &str) {
    if let Some(tray) = app.tray_by_id(ID) {
        // Windows corta los textos largos.
        let short: String = text.chars().take(120).collect();
        let _ = tray.set_tooltip(Some(short));
    }
}
