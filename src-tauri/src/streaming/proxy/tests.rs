//! El proxy contra un origen simulado que rechaza la URL a mitad de descarga.

use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::Arc;

use async_trait::async_trait;
use axum::extract::Path;
use axum::http::{header, HeaderMap, StatusCode};
use axum::response::IntoResponse;
use axum::routing::get;
use axum::Router;

use super::range::parse;
use super::Media;
use crate::cache::AudioCache;
use crate::db::Db;
use crate::error::AppResult;
use crate::model::{Track, TrackRef};
use crate::streaming::{Origin, Upstream};

fn data() -> Vec<u8> {
    (0..5000u32).map(|n| (n % 251) as u8).collect()
}

/// La URL "v0" deja de valer a partir del byte 2000.
async fn origin(Path(version): Path<u32>, headers: HeaderMap) -> impl IntoResponse {
    let data = data();
    let wanted = headers.get(header::RANGE).and_then(|v| v.to_str().ok());
    let range = parse(wanted, data.len() as u64).expect("range");
    if version == 0 && range.start >= 2000 {
        return StatusCode::FORBIDDEN.into_response();
    }
    let content = format!("bytes {}-{}/{}", range.start, range.end, data.len());
    let slice = data[range.start as usize..=range.end as usize].to_vec();
    (
        StatusCode::PARTIAL_CONTENT,
        [(header::CONTENT_RANGE, content)],
        slice,
    )
        .into_response()
}

struct Fake {
    base: String,
    renewals: Arc<AtomicU32>,
}

#[async_trait]
impl Origin for Fake {
    async fn resolve(&self, _track: &Track, force: bool) -> AppResult<Upstream> {
        if force {
            self.renewals.fetch_add(1, Ordering::SeqCst);
        }
        Ok(Upstream {
            url: format!("{}/{}", self.base, self.renewals.load(Ordering::SeqCst)),
            headers: vec![],
            mime: "audio/webm".to_owned(),
            expires_at: None,
        })
    }
}

#[tokio::test]
async fn serves_ranges_renews_expired_urls_and_caches() {
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
        .await
        .expect("bind");
    let base = format!("http://{}", listener.local_addr().expect("addr"));
    let router = Router::new()
        .route("/{version}", get(origin))
        .with_state(());
    tokio::spawn(async move { axum::serve(listener, router).await });

    let dir = std::env::temp_dir().join(format!("meis-proxy-{}", std::process::id()));
    std::fs::create_dir_all(&dir).expect("dir");
    let db = Db::open(&dir.join("test.db")).expect("db");
    let cache = Arc::new(AudioCache::new(db, dir.join("audio"), 100).expect("cache"));
    let renewals = Arc::new(AtomicU32::new(0));
    let fake = Arc::new(Fake {
        base,
        renewals: renewals.clone(),
    });
    let media = Media::with_chunk(
        cache.clone(),
        fake,
        reqwest::Client::new(),
        Arc::default(),
        1000,
    )
    .await
    .expect("proxy");
    let track = Track {
        id: "ytmusic:x".to_owned(),
        source: TrackRef::Stream {
            video_id: "x".to_owned(),
        },
        title: "x".to_owned(),
        artists: vec![],
        album: None,
        duration_ms: None,
        cover_url: None,
        cover_key: None,
    };
    let url = media.register(&track);
    let http = reqwest::Client::new();

    let full = http.get(&url).send().await.expect("get");
    assert_eq!(full.status(), 200);
    assert_eq!(full.bytes().await.expect("body"), data());
    assert_eq!(renewals.load(Ordering::SeqCst), 1);

    let part = http
        .get(&url)
        .header("Range", "bytes=4000-4099")
        .send()
        .await
        .expect("range");
    assert_eq!(part.status(), 206);
    assert_eq!(part.headers()["content-range"], "bytes 4000-4099/5000");
    assert_eq!(part.bytes().await.expect("body"), data()[4000..4100]);
    let key = super::track_key(&track);
    // El registro en la caché termina justo después de servir el último byte.
    for _ in 0..100 {
        if cache.get(&key).await.expect("cache").is_some() {
            break;
        }
        tokio::time::sleep(std::time::Duration::from_millis(20)).await;
    }
    assert_eq!(
        cache.get(&key).await.expect("cache").map(|e| e.size),
        Some(5000)
    );

    let forged = url.replace(media.token(), "0000");
    assert_eq!(http.get(forged).send().await.expect("get").status(), 403);
    let unknown = url.replace(&key, "nada");
    assert_eq!(http.get(unknown).send().await.expect("get").status(), 404);
    if let Err(error) = std::fs::remove_dir_all(dir) {
        eprintln!("temporal sin borrar: {error}");
    }
}
