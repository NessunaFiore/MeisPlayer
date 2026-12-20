//! Ventana de inicio de sesión: un WebView aparte, sin acceso a IPC.

use std::sync::Arc;
use std::time::Duration;

use tauri::{AppHandle, Manager, Url, WebviewUrl, WebviewWindow, WebviewWindowBuilder};

use crate::error::{AppError, AppResult};
use crate::session::{Cookie, Jar, SessionManager};

const LABEL: &str = "login";
const START: &str = "https://accounts.google.com/ServiceLogin?service=youtube&continue=https%3A%2F%2Fmusic.youtube.com%2F";
const SITES: [&str; 2] = ["https://music.youtube.com/", "https://www.youtube.com/"];
const POLL: Duration = Duration::from_millis(1500);

fn internal(error: impl ToString) -> AppError {
    AppError::Internal(error.to_string())
}

/// Abre (o enfoca) la ventana y espera en segundo plano a que haya sesión.
pub async fn open(app: AppHandle, session: Arc<SessionManager>) -> AppResult<()> {
    if let Some(window) = app.get_webview_window(LABEL) {
        return window.set_focus().map_err(internal);
    }
    let profile = crate::paths::DataDir::resolve()?.login_profile();
    let url: Url = START.parse().map_err(internal)?;
    let window = WebviewWindowBuilder::new(&app, LABEL, WebviewUrl::External(url))
        .title("MeisPlayer")
        .inner_size(520.0, 720.0)
        .data_directory(profile)
        .build()
        .map_err(internal)?;
    tauri::async_runtime::spawn(watch(app, window, session));
    Ok(())
}

async fn watch(app: AppHandle, window: WebviewWindow, session: Arc<SessionManager>) {
    loop {
        tokio::time::sleep(POLL).await;
        // Cerrada por el usuario.
        if app.get_webview_window(LABEL).is_none() {
            return;
        }
        let arrived = window
            .url()
            .is_ok_and(|url| url.host_str() == Some("music.youtube.com"));
        if !arrived {
            continue;
        }
        let jar = read_cookies(&window);
        if jar.is_signed_in() {
            if let Err(error) = session.sign_in(jar) {
                tracing::warn!(code = error.code(), "no se pudo guardar la sesión");
            }
            if let Err(error) = window.close() {
                tracing::warn!(%error, "no se pudo cerrar la ventana de sesión");
            }
            crate::app::refresh_account(&app).await;
            return;
        }
    }
}

fn read_cookies(window: &WebviewWindow) -> Jar {
    let mut found: Vec<Cookie> = Vec::new();
    for site in SITES {
        let Ok(url) = site.parse::<Url>() else {
            continue;
        };
        let Ok(cookies) = window.cookies_for_url(url) else {
            continue;
        };
        for cookie in cookies {
            let converted = Cookie {
                name: cookie.name().to_owned(),
                value: cookie.value().to_owned(),
                domain: cookie.domain().unwrap_or("youtube.com").to_owned(),
                path: cookie.path().unwrap_or("/").to_owned(),
                secure: cookie.secure().unwrap_or(true),
                expires: cookie
                    .expires_datetime()
                    .map_or(0.0, |t| t.unix_timestamp() as f64),
            };
            let repeated = found
                .iter()
                .any(|c| c.name == converted.name && c.domain == converted.domain);
            if !repeated {
                found.push(converted);
            }
        }
    }
    Jar::new(found)
}
