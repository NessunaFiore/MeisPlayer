use async_trait::async_trait;

use crate::error::AppResult;
use crate::model::Track;

/// Dirección reproducible de una pista remota.
#[derive(Debug, Clone)]
pub struct Upstream {
    pub url: String,
    pub headers: Vec<(String, String)>,
    pub mime: String,
    pub expires_at: Option<u64>,
}

/// Lo único que el proxy necesita saber del origen.
#[async_trait]
pub trait Origin: Send + Sync {
    /// `force` descarta la URL guardada (caducada o rechazada).
    async fn resolve(&self, track: &Track, force: bool) -> AppResult<Upstream>;
}

/// Una fuente propone vídeos para una pista, del mejor al peor.
#[async_trait]
pub trait AudioSource: Send + Sync {
    async fn candidates(&self, track: &Track) -> AppResult<Vec<String>>;
}
