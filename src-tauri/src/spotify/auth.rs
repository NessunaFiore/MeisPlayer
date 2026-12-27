//! OAuth del modo API. Claves y token viven cifrados con DPAPI, nunca en logs.

use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::Duration;

use axum::extract::{Query, State};
use axum::routing::get;
use axum::Router;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use tokio::sync::{mpsc, Mutex};

use crate::error::{AppError, AppResult};
use crate::model::{SpotifyMode, SpotifyStatus};
use crate::session::vault;

/// El mismo que se registraba en el panel de Spotify con v5.
const REDIRECT: &str = "http://127.0.0.1:8080/callback";
const TOKEN_URL: &str = "https://accounts.spotify.com/api/token";
const WAIT: Duration = Duration::from_secs(180);

#[derive(Default, Clone, Serialize, Deserialize)]
struct Config {
    mode: SpotifyMode,
    client_id: String,
    client_secret: String,
    refresh_token: String,
}

pub struct Account {
    path: PathBuf,
    config: Mutex<Config>,
}

impl Account {
    pub fn open(path: &Path) -> Self {
        let config = vault::read(path)
            .ok()
            .and_then(|bytes| serde_json::from_slice(&bytes).ok())
            .unwrap_or_default();
        Self {
            path: path.to_owned(),
            config: Mutex::new(config),
        }
    }

    fn save(&self, config: &Config) -> AppResult<()> {
        vault::write(&self.path, &serde_json::to_vec(config)?)
    }

    pub async fn status(&self) -> SpotifyStatus {
        let config = self.config.lock().await;
        SpotifyStatus {
            mode: config.mode,
            has_keys: !config.client_id.is_empty() && !config.client_secret.is_empty(),
            authorized: !config.refresh_token.is_empty(),
        }
    }

    pub async fn set_mode(&self, mode: SpotifyMode) -> AppResult<()> {
        let mut config = self.config.lock().await;
        config.mode = mode;
        self.save(&config)
    }

    pub async fn set_keys(&self, id: &str, secret: &str) -> AppResult<()> {
        let (id, secret) = (id.trim(), secret.trim());
        let valid = |s: &str| !s.is_empty() && s.chars().all(|c| c.is_ascii_alphanumeric());
        if !valid(id) || !valid(secret) {
            return Err(AppError::InvalidInput("claves de Spotify"));
        }
        let mut config = self.config.lock().await;
        config.client_id = id.to_owned();
        config.client_secret = secret.to_owned();
        config.refresh_token.clear();
        config.mode = SpotifyMode::Api;
        self.save(&config)
    }

    pub async fn forget(&self) -> AppResult<()> {
        let mut config = self.config.lock().await;
        *config = Config {
            mode: config.mode,
            ..Config::default()
        };
        self.save(&config)
    }

    async fn request(
        &self,
        http: &reqwest::Client,
        config: &Config,
        form: &[(&str, &str)],
    ) -> AppResult<Value> {
        let response = http
            .post(TOKEN_URL)
            .basic_auth(&config.client_id, Some(&config.client_secret))
            .form(form)
            .send()
            .await?;
        if !response.status().is_success() {
            return Err(AppError::AuthRequired);
        }
        Ok(response.json().await?)
    }

    /// Token de acceso vigente; se pide uno nuevo en cada búsqueda.
    pub async fn access_token(&self, http: &reqwest::Client) -> AppResult<String> {
        let mut config = self.config.lock().await;
        if config.refresh_token.is_empty() {
            return Err(AppError::AuthRequired);
        }
        let refresh = config.refresh_token.clone();
        let form = [
            ("grant_type", "refresh_token"),
            ("refresh_token", refresh.as_str()),
        ];
        let data = self.request(http, &config, &form).await?;
        if let Some(rotated) = data["refresh_token"].as_str() {
            config.refresh_token = rotated.to_owned();
            self.save(&config)?;
        }
        data["access_token"]
            .as_str()
            .map(str::to_owned)
            .ok_or(AppError::AuthRequired)
    }

    /// Abre el consentimiento en el navegador y espera la vuelta en local.
    pub async fn authorize(
        &self,
        http: &reqwest::Client,
        open: impl FnOnce(&str) -> AppResult<()>,
    ) -> AppResult<()> {
        let client_id = self.config.lock().await.client_id.clone();
        if client_id.is_empty() {
            return Err(AppError::InvalidInput("claves de Spotify"));
        }
        let mut random = [0u8; 16];
        getrandom::fill(&mut random).map_err(|e| AppError::Internal(e.to_string()))?;
        let state: String = random.iter().map(|b| format!("{b:02x}")).collect();
        let listener = tokio::net::TcpListener::bind("127.0.0.1:8080").await?;
        let consent = reqwest::Url::parse_with_params(
            "https://accounts.spotify.com/authorize",
            &[
                ("client_id", client_id.as_str()),
                ("response_type", "code"),
                ("redirect_uri", REDIRECT),
                ("scope", "playlist-read-private playlist-read-collaborative"),
                ("state", &state),
            ],
        )
        .map_err(|e| AppError::Internal(e.to_string()))?;
        open(consent.as_str())?;
        let code = tokio::time::timeout(WAIT, callback(listener, state))
            .await
            .map_err(|_| AppError::AuthRequired)??;
        let mut config = self.config.lock().await;
        let form = [
            ("grant_type", "authorization_code"),
            ("code", code.as_str()),
            ("redirect_uri", REDIRECT),
        ];
        let data = self.request(http, &config, &form).await?;
        config.refresh_token = data["refresh_token"]
            .as_str()
            .ok_or(AppError::AuthRequired)?
            .to_owned();
        config.mode = SpotifyMode::Api;
        self.save(&config)
    }
}

#[derive(Deserialize)]
struct Answer {
    code: Option<String>,
    state: Option<String>,
}

type Reply = Arc<(String, mpsc::Sender<Option<String>>)>;

async fn answer(State(reply): State<Reply>, Query(query): Query<Answer>) -> &'static str {
    // Una respuesta con otro `state` no es nuestra: se ignora.
    if query.state.as_deref() != Some(reply.0.as_str()) {
        return "MeisPlayer: respuesta no reconocida.";
    }
    let _ = reply.1.send(query.code).await;
    "MeisPlayer: ya puedes cerrar esta pestaña."
}

async fn callback(listener: tokio::net::TcpListener, state: String) -> AppResult<String> {
    let (sender, mut receiver) = mpsc::channel(1);
    let app = Router::new()
        .route("/callback", get(answer))
        .with_state(Arc::new((state, sender)));
    tokio::select! {
        code = receiver.recv() => code.flatten().ok_or(AppError::AuthRequired),
        ended = async { axum::serve(listener, app).await } => {
            ended?;
            Err(AppError::AuthRequired)
        }
    }
}
