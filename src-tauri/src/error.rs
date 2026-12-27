//! Errores de la aplicación. Al frontend solo llega el código, nunca el detalle interno.

use serde::{ser::SerializeStruct, Serialize, Serializer};

#[derive(Debug, thiserror::Error)]
pub enum AppError {
    #[error("error de base de datos: {0}")]
    Db(#[from] rusqlite::Error),
    #[error("error de archivo: {0}")]
    Io(#[from] std::io::Error),
    #[error("error de red: {0}")]
    Network(String),
    #[error("no hay ninguna fuente disponible")]
    SourceUnavailable,
    #[error("se necesita iniciar sesión")]
    AuthRequired,
    #[error("la cuenta no tiene permiso")]
    Forbidden,
    #[error("demasiadas peticiones seguidas")]
    RateLimited,
    #[error("contenido con restricción de edad")]
    AgeRestricted,
    #[error("yt-dlp necesita actualizarse")]
    YtdlpOutdated,
    #[error("fallo de ffmpeg: {0}")]
    Ffmpeg(String),
    #[error("no encontrado")]
    NotFound,
    #[error("dato no válido: {0}")]
    InvalidInput(&'static str),
    #[error("error interno: {0}")]
    Internal(String),
}

pub type AppResult<T> = Result<T, AppError>;

impl AppError {
    pub fn code(&self) -> &'static str {
        match self {
            Self::Db(_) => "db",
            Self::Io(_) => "io",
            Self::Network(_) => "network",
            Self::SourceUnavailable => "source_unavailable",
            Self::AuthRequired => "auth_required",
            Self::Forbidden => "forbidden",
            Self::RateLimited => "rate_limited",
            Self::AgeRestricted => "age_restricted",
            Self::YtdlpOutdated => "ytdlp_outdated",
            Self::Ffmpeg(_) => "ffmpeg",
            Self::NotFound => "not_found",
            Self::InvalidInput(_) => "invalid_input",
            Self::Internal(_) => "internal",
        }
    }

    pub fn retryable(&self) -> bool {
        matches!(
            self,
            Self::Db(_)
                | Self::Io(_)
                | Self::Network(_)
                | Self::SourceUnavailable
                | Self::RateLimited
        )
    }
}

impl From<serde_json::Error> for AppError {
    fn from(error: serde_json::Error) -> Self {
        Self::Internal(error.to_string())
    }
}

impl From<reqwest::Error> for AppError {
    fn from(error: reqwest::Error) -> Self {
        // La URL puede llevar firmas: nunca se conserva.
        Self::Network(error.without_url().to_string())
    }
}

impl Serialize for AppError {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        tracing::warn!(error = %self, "comando fallido");
        let mut state = serializer.serialize_struct("AppError", 2)?;
        state.serialize_field("code", self.code())?;
        state.serialize_field("retryable", &self.retryable())?;
        state.end()
    }
}
