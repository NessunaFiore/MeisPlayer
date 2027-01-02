//! Salida a internet. Los temas personalizados solo tocan la biblioteca y la tienen cerrada, salvo
//! para la letra y la portada que se ve en Discord. Todo lo que se conecta pasa por aquí, así que no
//! depende de que cada función se acuerde de mirarlo.

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;

use reqwest::dns::{Addrs, Name, Resolve, Resolving};
use reqwest::ClientBuilder;

use crate::error::{AppError, AppResult};

/// Lo único que se abre con la salida cerrada: letras y portadas para Discord.
const ALLOWED: [&str; 2] = ["lrclib.net", "itunes.apple.com"];

/// Party online, puente y buzón. Al compilar con `MEIS_SERVER` se prueba contra uno propio.
pub const SERVER: &str = match option_env!("MEIS_SERVER") {
    Some(server) => server,
    None => "https://meisplayer-party.raiversawada.workers.dev",
};

static CLOSED: AtomicBool = AtomicBool::new(false);

/// Se decide al arrancar: cambiar de tema reabre la app.
pub fn set_closed(closed: bool) {
    CLOSED.store(closed, Ordering::Relaxed);
}

pub fn closed() -> bool {
    CLOSED.load(Ordering::Relaxed)
}

/// Para lo que sale por otro programa, como yt-dlp.
pub fn check() -> AppResult<()> {
    if closed() {
        return Err(AppError::Network("este tema no usa internet".to_owned()));
    }
    Ok(())
}

pub fn client() -> ClientBuilder {
    build(closed())
}

fn build(closed: bool) -> ClientBuilder {
    let builder = reqwest::Client::builder();
    if closed {
        // Sin proxy: con uno, la dirección la buscaría él.
        return builder.no_proxy().dns_resolver(Arc::new(Few));
    }
    builder
}

/// Solo encuentra las direcciones permitidas.
struct Few;

impl Resolve for Few {
    fn resolve(&self, name: Name) -> Resolving {
        Box::pin(async move {
            if !ALLOWED.contains(&name.as_str()) {
                return Err("este tema no usa internet".into());
            }
            let found = tokio::net::lookup_host((name.as_str(), 0)).await?;
            let found: Vec<_> = found.collect();
            Ok(Box::new(found.into_iter()) as Addrs)
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn a_closed_client_reaches_nothing_else() {
        // «localhost» existe siempre: si falla, es porque no se busca ninguna dirección.
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
            .await
            .expect("puerto");
        let url = format!(
            "http://localhost:{}/",
            listener.local_addr().expect("dirección").port()
        );
        let http = build(true).build().expect("cliente");
        let error = http.get(url).send().await.expect_err("sin salida");
        assert!(error.is_connect());
        let arrived =
            tokio::time::timeout(std::time::Duration::from_millis(100), listener.accept()).await;
        assert!(arrived.is_err());
    }

    #[tokio::test]
    #[ignore = "usa internet"]
    async fn a_closed_client_still_finds_lyrics_and_covers() {
        let http = build(true).build().expect("cliente");
        for url in [
            "https://lrclib.net/api/search?track_name=Yellow&artist_name=Coldplay",
            "https://itunes.apple.com/search?term=coldplay&limit=1",
        ] {
            let answer = http.get(url).send().await.expect("respuesta");
            assert!(answer.status().is_success(), "{url}");
        }
        assert!(http.get("https://music.youtube.com/").send().await.is_err());
    }
}
