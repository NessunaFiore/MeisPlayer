//! Botones bajo la miniatura de la barra de tareas.

use std::cell::{Cell, RefCell};

use tauri::{AppHandle, Manager};
use windows::core::w;
use windows::Win32::Foundation::{HWND, LPARAM, LRESULT, WPARAM};
use windows::Win32::System::Com::{CoCreateInstance, CLSCTX_INPROC_SERVER};
use windows::Win32::UI::Shell::{
    DefSubclassProc, ITaskbarList3, SetWindowSubclass, TaskbarList, THBF_ENABLED, THBN_CLICKED,
    THB_FLAGS, THB_ICON, THUMBBUTTON,
};
use windows::Win32::UI::WindowsAndMessaging::{RegisterWindowMessageW, WM_COMMAND};

use super::thumbicons::{icon, Glyph};
use crate::app::{window, AppState};
use crate::player::Controller;

const PREVIOUS: u32 = 1;
const TOGGLE: u32 = 2;
const NEXT: u32 = 3;

thread_local! {
    static APP: RefCell<Option<AppHandle>> = const { RefCell::new(None) };
    static PLAYING: Cell<bool> = const { Cell::new(false) };
    static CREATED: Cell<u32> = const { Cell::new(0) };
}

fn button(id: u32, glyph: Glyph) -> THUMBBUTTON {
    THUMBBUTTON {
        dwMask: THB_ICON | THB_FLAGS,
        iId: id,
        hIcon: icon(glyph),
        dwFlags: THBF_ENABLED,
        ..Default::default()
    }
}

fn apply(hwnd: HWND, add: bool) {
    let toggle = if PLAYING.get() {
        Glyph::Pause
    } else {
        Glyph::Play
    };
    let buttons = [
        button(PREVIOUS, Glyph::Previous),
        button(TOGGLE, toggle),
        button(NEXT, Glyph::Next),
    ];
    // SAFETY: COM ya está iniciado en el hilo de la ventana; los iconos viven con el proceso.
    let done = unsafe {
        CoCreateInstance::<_, ITaskbarList3>(&TaskbarList, None, CLSCTX_INPROC_SERVER).and_then(
            |list| {
                if add {
                    list.ThumbBarAddButtons(hwnd, &buttons)
                } else {
                    list.ThumbBarUpdateButtons(hwnd, &buttons)
                }
            },
        )
    };
    if let Err(error) = done {
        tracing::debug!(%error, "botones de la barra de tareas no disponibles");
    }
}

unsafe extern "system" fn procedure(
    hwnd: HWND,
    message: u32,
    wparam: WPARAM,
    lparam: LPARAM,
    _id: usize,
    _data: usize,
) -> LRESULT {
    if message == CREATED.get() {
        apply(hwnd, true);
    } else if message == WM_COMMAND && (wparam.0 >> 16) as u32 == THBN_CLICKED {
        let clicked = (wparam.0 & 0xFFFF) as u32;
        if let Some(app) = APP.with_borrow(Clone::clone) {
            tauri::async_runtime::spawn(async move {
                let player = app.state::<AppState>().player.clone();
                match clicked {
                    PREVIOUS => player.apply(Controller::previous),
                    TOGGLE => player.apply(Controller::toggle),
                    NEXT => player.apply(Controller::next),
                    _ => {}
                }
            });
        }
        return LRESULT(0);
    }
    // SAFETY: se reenvían los mismos argumentos recibidos.
    unsafe { DefSubclassProc(hwnd, message, wparam, lparam) }
}

fn main_window(app: &AppHandle) -> Option<HWND> {
    window::LABELS
        .iter()
        .find_map(|label| app.get_webview_window(label))?
        .hwnd()
        .ok()
}

/// Debe llamarse desde el hilo de la interfaz.
pub fn install(app: &AppHandle) {
    let Some(hwnd) = main_window(app) else { return };
    APP.set(Some(app.clone()));
    // SAFETY: la ventana es de este hilo y `procedure` vive todo el proceso.
    unsafe {
        CREATED.set(RegisterWindowMessageW(w!("TaskbarButtonCreated")));
        let _ = SetWindowSubclass(hwnd, Some(procedure), 1, 0);
    }
    apply(hwnd, true);
}

pub fn set_playing(app: &AppHandle, playing: bool) {
    let handle = app.clone();
    let _ = app.run_on_main_thread(move || {
        if PLAYING.replace(playing) != playing {
            if let Some(hwnd) = main_window(&handle) {
                apply(hwnd, false);
            }
        }
    });
}
