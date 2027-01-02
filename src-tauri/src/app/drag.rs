//! Mover las ventanas sin marco.
//!
//! No se usa `start_dragging` de Tauri: si el botón ya se soltó cuando llega la orden (un clic rápido),
//! se queda creyendo que la ventana se está moviendo y no vuelve a moverla hasta reiniciar.

use tauri::Window;

/// Windows mueve la ventana hasta que se suelte el botón. Debe llamarse desde el hilo de la ventana.
#[cfg(windows)]
pub fn start(window: &Window) -> tauri::Result<()> {
    use windows::Win32::Foundation::{HWND, LPARAM, POINT, WPARAM};
    use windows::Win32::UI::Input::KeyboardAndMouse::{
        GetAsyncKeyState, ReleaseCapture, VK_LBUTTON, VK_RBUTTON,
    };
    use windows::Win32::UI::WindowsAndMessaging::{
        GetCursorPos, GetSystemMetrics, PostMessageW, HTCAPTION, SM_SWAPBUTTON, WM_NCLBUTTONDOWN,
    };

    let hwnd = HWND(window.hwnd()?.0);
    let mut at = POINT::default();
    // SAFETY: son consultas del ratón y un mensaje a una ventana propia que sigue abierta.
    let sent = unsafe {
        // Con los botones intercambiados, el principal es el derecho.
        let main = if GetSystemMetrics(SM_SWAPBUTTON) == 0 {
            VK_LBUTTON
        } else {
            VK_RBUTTON
        };
        // El bit alto, el del signo, indica que está pulsado.
        if GetAsyncKeyState(i32::from(main.0)) >= 0 {
            return Ok(());
        }
        GetCursorPos(&mut at)
            .and_then(|()| ReleaseCapture())
            .and_then(|()| {
                let point = (at.y << 16) | (at.x & 0xffff);
                PostMessageW(
                    Some(hwnd),
                    WM_NCLBUTTONDOWN,
                    WPARAM(HTCAPTION as usize),
                    LPARAM(point as isize),
                )
            })
    };
    if let Err(error) = sent {
        tracing::debug!(%error, "no se pudo mover la ventana");
    }
    Ok(())
}

#[cfg(not(windows))]
pub fn start(window: &Window) -> tauri::Result<()> {
    window.start_dragging()
}
