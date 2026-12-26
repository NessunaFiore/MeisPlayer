//! Peticiones a la API interna de YouTube Music, anónimas o con sesión.

use std::sync::Arc;

use serde_json::{json, Value};

use crate::error::{AppError, AppResult};
use crate::session::SessionManager;

const BASE: &str = "https://music.youtube.com/youtubei/v1";
const ORIGIN: &str = "https://music.youtube.com";
const CLIENT_VERSION: &str = "1.20261201.01.00";

pub struct Client {
    http: reqwest::Client,
    session: Arc<SessionManager>,
    language: std::sync::Mutex<String>,
}

impl Client {
    pub fn new(http: reqwest::Client, session: Arc<SessionManager>, language: &str) -> Self {
        Self {
            http,
            session,
            language: std::sync::Mutex::new(language.to_owned()),
        }
    }

    pub fn set_language(&self, language: &str) {
        *self
            .language
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner) = language.to_owned();
    }

    fn language(&self) -> String {
        self.language
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone()
    }

    /// Lista de canales tal como la entrega la web; lleva un prefijo antes del JSON.
    pub(super) async fn account_switcher(&self) -> AppResult<Value> {
        let mut request = self
            .http
            .get("https://music.youtube.com/getAccountSwitcherEndpoint");
        for (name, value) in self.session.headers().into_iter().flatten() {
            request = request.header(name, value);
        }
        let body = request.send().await?.error_for_status()?.text().await?;
        let start = body.find('{').unwrap_or(0);
        Ok(serde_json::from_str(&body[start..])?)
    }

    /// Petición GET con la cuenta y el canal elegidos.
    pub(super) async fn visit(&self, url: reqwest::Url) -> AppResult<()> {
        let headers = self.session.headers().ok_or(AppError::AuthRequired)?;
        let mut request = self.http.get(url).header("Origin", ORIGIN);
        for (name, value) in headers {
            request = request.header(name, value);
        }
        if let Some(page) = self.session.page_id() {
            request = request.header("X-Goog-PageId", page);
        }
        request.send().await?.error_for_status()?;
        Ok(())
    }

    pub(super) fn signed_in(&self) -> bool {
        self.session.headers().is_some()
    }

    /// `signed` adjunta las cookies si hay sesión.
    pub(super) async fn post(
        &self,
        endpoint: &str,
        mut body: Value,
        signed: bool,
    ) -> AppResult<Value> {
        body["context"] = json!({
            "client": { "clientName": "WEB_REMIX", "clientVersion": CLIENT_VERSION, "hl": self.language() }
        });
        let page = signed.then(|| self.session.page_id()).flatten();
        if let Some(page) = &page {
            body["context"]["user"] = json!({ "onBehalfOfUser": page });
        }
        let separator = if endpoint.contains('?') { '&' } else { '?' };
        let mut request = self
            .http
            .post(format!("{BASE}/{endpoint}{separator}prettyPrint=false"))
            .header("Origin", "https://music.youtube.com")
            .header("x-origin", "https://music.youtube.com")
            .json(&body);
        let headers = signed.then(|| self.session.headers()).flatten();
        let with_session = headers.is_some();
        for (name, value) in headers.into_iter().flatten() {
            request = request.header(name, value);
        }
        if let Some(page) = page {
            request = request.header("X-Goog-PageId", page);
        }
        let response = request.send().await?;
        let status = response.status();
        if with_session && matches!(status.as_u16(), 401 | 403) {
            self.session.mark_expired();
            return Err(AppError::AuthRequired);
        }
        if !status.is_success() {
            return Err(AppError::Network(format!(
                "YouTube Music respondió {status}"
            )));
        }
        Ok(response.json().await?)
    }
}
