//! Construcción de la aplicación: plugins, estado y comandos.

mod covers;
pub mod drag;
mod events;
pub mod login;
pub mod mini;
mod renew;
mod state;
pub mod v5;
pub mod window;

use std::sync::Arc;

use tauri::{Manager, RunEvent, WindowEvent};
use tauri_plugin_window_state::StateFlags;

pub use state::AppState;

pub fn run() {
    let result = tauri::Builder::default()
        // La instancia única debe registrarse antes que el resto de plugins.
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            window::focus(app)
        }))
        // Sin recordar visibilidad ni marco: la principal no debe reaparecer oculta.
        .plugin(
            tauri_plugin_window_state::Builder::default()
                .with_state_flags(StateFlags::all() - StateFlags::VISIBLE - StateFlags::DECORATIONS)
                .build(),
        )
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_dialog::init())
        .register_uri_scheme_protocol("cover", |context, request| {
            let state = context.app_handle().state::<AppState>();
            covers::serve(&state, &request)
        })
        .setup(|app| {
            let data = crate::paths::DataDir::resolve()?;
            crate::logging::init(&data.logs())?;
            let sink = Arc::new(events::WindowEvents(app.handle().clone()));
            let state = tauri::async_runtime::block_on(AppState::open(&data, sink))?;
            tauri::async_runtime::block_on(async {
                if let Err(error) = v5::import(&state).await {
                    tracing::warn!(
                        code = error.code(),
                        "no se pudo leer la configuración de v5"
                    );
                }
            });
            let settings = tauri::async_runtime::block_on(state.db.call(crate::settings::load))?;
            app.manage(state);
            window::open(app, settings.skin)?;
            crate::integrations::start(app.handle(), settings)?;
            // Al arrancar se recogen los cambios de las carpetas sin bloquear la ventana.
            let handle = app.handle().clone();
            tauri::async_runtime::spawn(async move {
                if let Err(error) = handle.state::<AppState>().scanner.scan_all().await {
                    tracing::warn!(code = error.code(), "no se pudo revisar la biblioteca");
                }
            });
            if crate::net::closed() {
                tracing::info!(version = env!("CARGO_PKG_VERSION"), "inicio sin internet");
                return Ok(());
            }
            // Fotos de los artistas de la biblioteca, en segundo plano y sin prisa.
            app.state::<AppState>().artists.start();
            // Sesiones guardadas antes de tener foto de perfil.
            let handle = app.handle().clone();
            tauri::async_runtime::spawn(async move {
                let status = handle.state::<AppState>().session.status();
                if status.connected && status.photo_url.is_none() {
                    refresh_account(&handle).await;
                }
            });
            tauri::async_runtime::spawn(crate::commands::cache::keep_covers(app.handle().clone()));
            tauri::async_runtime::spawn(renew::run(app.handle().clone()));
            tauri::async_runtime::spawn(crate::commands::sync::keep_synced(app.handle().clone()));
            tracing::info!(version = env!("CARGO_PKG_VERSION"), "inicio");
            Ok(())
        })
        .invoke_handler(crate::commands::handler())
        .on_window_event(|window, event| {
            // Sin la ventana principal no debe quedar viva la de inicio de sesión.
            if let WindowEvent::CloseRequested { api, .. } = event {
                let tray = window
                    .app_handle()
                    .try_state::<crate::integrations::Integrations>()
                    .is_some_and(|i| i.closes_to_tray());
                if tray && window::LABELS.contains(&window.label()) {
                    api.prevent_close();
                    match window.hide() {
                        Ok(()) => crate::integrations::hidden_notice(window.app_handle()),
                        Err(error) => tracing::warn!(%error, "no se pudo ocultar la ventana"),
                    }
                }
            }
            if matches!(event, WindowEvent::Focused(true)) {
                crate::commands::sync::window_opened(window.app_handle());
            }
            if matches!(event, WindowEvent::Destroyed) {
                if window::LABELS.contains(&window.label()) {
                    window.app_handle().exit(0);
                } else if window.label() == mini::LABEL {
                    window::focus(window.app_handle());
                }
            }
        })
        .build(tauri::generate_context!());

    match result {
        Ok(app) => app.run(|handle, event| {
            if let RunEvent::Exit = event {
                let state = handle.state::<AppState>();
                tauri::async_runtime::block_on(async {
                    state.player.flush().await;
                    crate::commands::sync::before_closing(&state).await;
                });
            }
        }),
        Err(error) => {
            tracing::error!(%error, "no se pudo iniciar la aplicación");
            std::process::exit(1);
        }
    }
}

/// Pide el nombre de la cuenta recién conectada; si falla, la sesión sigue valiendo.
pub async fn refresh_account(app: &tauri::AppHandle) {
    let state = app.state::<AppState>();
    if let Some(last) = state.session.profile_to_settle() {
        // Si no se puede comprobar, se pregunta como la primera vez.
        let belongs = state
            .innertube
            .profiles()
            .await
            .is_ok_and(|found| found.iter().any(|p| p.id == last));
        if let Err(error) = state.session.settle_profile(last, belongs) {
            tracing::warn!(code = error.code(), "no se pudo recuperar el canal");
        }
    }
    match state.innertube.account().await {
        Ok(Some((name, photo))) => {
            if let Err(error) = state.session.set_account(name, photo) {
                tracing::warn!(
                    code = error.code(),
                    "no se pudo guardar el nombre de cuenta"
                );
            }
        }
        Ok(None) => {}
        Err(error) => tracing::warn!(%error, "no se pudo leer la cuenta"),
    }
}
