//! Estado único de la sesión.

use std::path::PathBuf;
use std::sync::{Arc, Mutex, PoisonError};
use std::time::{SystemTime, UNIX_EPOCH};

use serde::{Deserialize, Serialize};
use ts_rs::TS;

use super::cookie_file::{purge, CookieFile};
use super::cookies::Jar;
use super::import::{self, Browser};
use super::{sapisid, vault};
use crate::error::{AppError, AppResult};
use crate::events::EventSink;
use crate::paths::DataDir;

#[derive(Debug, Clone, Default, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct SessionStatus {
    pub connected: bool,
    pub account_name: Option<String>,
    pub photo_url: Option<String>,
    pub expired: bool,
    /// Ya se eligió con qué canal usar la cuenta.
    pub profile_chosen: bool,
    /// Hay una sesión de la versión 5 que se puede importar.
    pub legacy_available: bool,
}

#[derive(Default, Serialize, Deserialize)]
struct Stored {
    jar: Jar,
    account_name: Option<String>,
    #[serde(default)]
    photo_url: Option<String>,
    /// Canal elegido; vacío para el principal.
    #[serde(default)]
    profile: Option<String>,
}

#[derive(Default)]
struct State {
    stored: Option<Stored>,
    expired: bool,
}

pub struct SessionManager {
    file: PathBuf,
    legacy: PathBuf,
    temp: PathBuf,
    state: Mutex<State>,
    sink: Arc<dyn EventSink>,
}

impl SessionManager {
    pub fn open(data: &DataDir, sink: Arc<dyn EventSink>) -> Self {
        let file = data.session();
        let temp = data.session_temp();
        purge(&temp);
        let stored = file.exists().then(|| {
            vault::read(&file)
                .and_then(|bytes| Ok(serde_json::from_slice::<Stored>(&bytes)?))
                .inspect_err(|error| tracing::warn!(code = error.code(), "sesión ilegible"))
                .ok()
        });
        Self {
            file,
            legacy: data.legacy_session(),
            temp,
            state: Mutex::new(State {
                stored: stored.flatten(),
                expired: false,
            }),
            sink,
        }
    }

    fn lock(&self) -> std::sync::MutexGuard<'_, State> {
        self.state.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub fn status(&self) -> SessionStatus {
        let state = self.lock();
        SessionStatus {
            connected: state.stored.is_some(),
            account_name: state.stored.as_ref().and_then(|s| s.account_name.clone()),
            photo_url: state.stored.as_ref().and_then(|s| s.photo_url.clone()),
            expired: state.expired,
            profile_chosen: state.stored.as_ref().is_some_and(|s| s.profile.is_some()),
            legacy_available: self.legacy.exists(),
        }
    }

    fn notify(&self) {
        match serde_json::to_value(self.status()) {
            Ok(value) => self.sink.emit("session://changed", value),
            Err(error) => tracing::error!(%error, "estado de sesión no serializable"),
        }
    }

    fn persist(&self, stored: &Stored) -> AppResult<()> {
        vault::write(&self.file, &serde_json::to_vec(stored)?)
    }

    /// Guarda cookies nuevas si de verdad son de una sesión iniciada.
    pub fn sign_in(&self, jar: Jar) -> AppResult<()> {
        if !jar.is_signed_in() {
            return Err(AppError::InvalidInput(
                "las cookies no contienen una sesión",
            ));
        }
        let stored = Stored {
            jar,
            account_name: None,
            photo_url: None,
            profile: None,
        };
        self.persist(&stored)?;
        *self.lock() = State {
            stored: Some(stored),
            expired: false,
        };
        self.notify();
        Ok(())
    }

    pub fn set_account(&self, name: String, photo_url: Option<String>) -> AppResult<()> {
        {
            let mut state = self.lock();
            let Some(stored) = state.stored.as_mut() else {
                return Ok(());
            };
            stored.account_name = Some(name);
            stored.photo_url = photo_url;
            self.persist(stored)?;
        }
        self.notify();
        Ok(())
    }

    /// Cambia de canal; el nombre se vuelve a leer después.
    pub fn select_profile(&self, id: String) -> AppResult<()> {
        {
            let mut state = self.lock();
            let Some(stored) = state.stored.as_mut() else {
                return Ok(());
            };
            stored.profile = Some(id);
            stored.account_name = None;
            stored.photo_url = None;
            self.persist(stored)?;
        }
        self.notify();
        Ok(())
    }

    /// Identificador del canal de marca elegido, si lo hay.
    pub fn page_id(&self) -> Option<String> {
        let state = self.lock();
        let id = state.stored.as_ref()?.profile.clone()?;
        Some(id).filter(|id| !id.is_empty())
    }

    pub fn sign_out(&self) -> AppResult<()> {
        *self.lock() = State::default();
        if self.file.exists() {
            std::fs::remove_file(&self.file)?;
        }
        self.notify();
        Ok(())
    }

    /// Permite volver a probar las cookies guardadas.
    pub fn retry(&self) {
        self.lock().expired = false;
    }

    /// El origen rechazó las cookies.
    pub fn mark_expired(&self) {
        {
            let mut state = self.lock();
            if state.stored.is_none() || state.expired {
                return;
            }
            state.expired = true;
        }
        self.notify();
    }

    /// Cabeceras para InnerTube; `None` sin sesión.
    pub fn headers(&self) -> Option<Vec<(&'static str, String)>> {
        let state = self.lock();
        // Unas cookies rechazadas no se vuelven a enviar.
        if state.expired {
            return None;
        }
        let jar = &state.stored.as_ref()?.jar;
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |t| t.as_secs());
        Some(vec![
            ("Cookie", jar.header()),
            ("Authorization", sapisid::authorization(jar.sapisid()?, now)),
            ("X-Goog-AuthUser", "0".to_owned()),
        ])
    }

    /// Archivo temporal para una llamada a yt-dlp.
    pub fn cookie_file(&self) -> AppResult<Option<CookieFile>> {
        let jar = self.lock().stored.as_ref().map(|s| s.jar.clone());
        jar.map(|jar| CookieFile::create(&self.temp, &jar))
            .transpose()
    }

    pub fn import_file(&self, path: &std::path::Path) -> AppResult<()> {
        self.sign_in(import::from_file(path)?)
    }

    pub async fn import_browser(&self, browser: Browser) -> AppResult<()> {
        self.sign_in(import::from_browser(browser, &self.temp).await?)
    }

    pub fn import_v5(&self) -> AppResult<()> {
        self.sign_in(import::from_v5(&self.legacy)?)
    }
}

#[cfg(test)]
#[path = "manager_tests.rs"]
mod tests;
