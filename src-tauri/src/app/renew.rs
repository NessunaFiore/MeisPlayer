//! Mantiene viva la sesión: la revisa de vez en cuando y la renueva si caducó.

use std::sync::atomic::Ordering;
use std::time::Duration;

use tauri::{AppHandle, Manager};

use super::{login, AppState};
use crate::error::AppResult;

/// Deja que la ventana cargue antes de la primera revisión.
const FIRST: Duration = Duration::from_secs(8);
const EVERY: Duration = Duration::from_secs(6 * 60 * 60);
/// Descanso tras cada renovación, para no insistirle a Google.
const REST: Duration = Duration::from_secs(5 * 60);

pub async fn run(app: AppHandle) {
    let mut wait = FIRST;
    loop {
        let state = app.state::<AppState>();
        tokio::select! {
            () = state.session.rejected.notified() => {}
            () = tokio::time::sleep(wait) => {}
        }
        wait = EVERY;
        if !state.auto_renew.load(Ordering::Relaxed) || !state.session.status().connected {
            continue;
        }
        match check(&app).await {
            Ok(false) => {}
            Ok(true) => tokio::time::sleep(REST).await,
            Err(error) => tracing::warn!(%error, "no se pudo revisar la sesión"),
        }
    }
}

/// `true` si hubo que intentar renovarla.
async fn check(app: &AppHandle) -> AppResult<bool> {
    let state = app.state::<AppState>();
    if !state.session.status().expired {
        // Con cookies caducadas YouTube responde, pero sin cuenta.
        if state.innertube.account().await?.is_some() {
            return Ok(false);
        }
        state.session.mark_expired();
    }
    let renewed = login::renew(app, &state.session).await?;
    tracing::info!(renewed, "renovación de la sesión");
    if renewed {
        super::refresh_account(app).await;
    }
    Ok(true)
}
