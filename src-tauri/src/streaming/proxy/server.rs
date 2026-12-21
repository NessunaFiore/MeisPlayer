use std::sync::Arc;

use axum::http::{header, HeaderValue};
use axum::middleware::map_response;
use axum::response::Response;
use axum::routing::get;
use axum::Router;
use tokio::net::TcpListener;

use super::handler::serve_track;
use super::Media;
use crate::error::{AppError, AppResult};

pub async fn bind() -> AppResult<TcpListener> {
    Ok(TcpListener::bind("127.0.0.1:0").await?)
}

/// Secreto nuevo en cada sesión: otras aplicaciones no pueden pedir audio.
pub fn token() -> AppResult<String> {
    let mut bytes = [0u8; 16];
    getrandom::fill(&mut bytes).map_err(|e| AppError::Internal(e.to_string()))?;
    Ok(bytes.iter().map(|b| format!("{b:02x}")).collect())
}

/// La interfaz procesa las muestras (ecualizador), y para eso el navegador exige esta cabecera.
/// El acceso lo sigue limitando el secreto de la ruta.
async fn readable(mut response: Response) -> Response {
    let any = HeaderValue::from_static("*");
    response
        .headers_mut()
        .insert(header::ACCESS_CONTROL_ALLOW_ORIGIN, any);
    response
}

pub fn serve(listener: TcpListener, media: Arc<Media>) {
    let router = Router::new()
        .route("/{token}/a/{key}", get(serve_track))
        .layer(map_response(readable))
        .with_state(media);
    tokio::spawn(async move {
        if let Err(error) = axum::serve(listener, router).await {
            tracing::error!(%error, "el proxy de audio se detuvo");
        }
    });
}
