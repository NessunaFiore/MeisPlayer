//! Portada en la mayor resolución que ofrezca cada origen.

use std::path::{Path, PathBuf};

use crate::library::covers;

/// Lado máximo de la portada incrustada; nunca se amplía una imagen menor.
const MAX_SIDE: u32 = 1000;

/// Direcciones a probar, de mejor a peor; la original siempre al final.
fn candidates(url: &str) -> Vec<String> {
    let mut found = Vec::new();
    if url.contains("scdn.co/") || url.contains("spotifycdn.com/") {
        // El código de la imagen indica su tamaño: estos son 64 y 300 px.
        for small in ["ab67616d00001e02", "ab67616d00004851"] {
            if url.contains(small) {
                found.push(url.replace(small, "ab67616d0000b273"));
            }
        }
    } else if url.contains("googleusercontent.com/") || url.contains("ggpht.com/") {
        if let Some((base, _)) = url.rsplit_once("=w") {
            found.push(format!("{base}=w1200-h1200-l90-rj"));
        } else if let Some((base, _)) = url.rsplit_once("=s") {
            found.push(format!("{base}=s1200"));
        }
    } else if let Some((_, rest)) = url.split_once("i.ytimg.com/vi/") {
        if let Some((id, _)) = rest.split_once('/') {
            for name in ["maxresdefault", "sddefault"] {
                found.push(format!("https://i.ytimg.com/vi/{id}/{name}.jpg"));
            }
        }
    }
    found.push(url.to_owned());
    found
}

/// Descarga la mejor disponible y la deja cuadrada en `work`.
pub async fn fetch(http: &reqwest::Client, url: &str, work: &Path) -> Option<PathBuf> {
    let original = work.join("cover.orig");
    for address in candidates(url) {
        let Ok(response) = http.get(&address).send().await else {
            continue;
        };
        let Ok(response) = response.error_for_status() else {
            continue;
        };
        let Ok(bytes) = response.bytes().await else {
            continue;
        };
        std::fs::write(&original, bytes).ok()?;
        let square = work.join("cover.jpg");
        let done = covers::square_at_most(&original, &square, MAX_SIDE).await;
        if matches!(done, Ok(true)) {
            return Some(square);
        }
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn asks_for_the_large_version_first() {
        let spotify = candidates("https://i.scdn.co/image/ab67616d00001e02ff");
        assert_eq!(spotify[0], "https://i.scdn.co/image/ab67616d0000b273ff");
        let music = candidates("https://lh3.googleusercontent.com/x=w60-h60-l90-rj");
        assert_eq!(
            music[0],
            "https://lh3.googleusercontent.com/x=w1200-h1200-l90-rj"
        );
        let video = candidates("https://i.ytimg.com/vi/abc/hqdefault.jpg?sqp=1");
        assert!(video[0].ends_with("/abc/maxresdefault.jpg"));
        assert_eq!(
            video.last().map(String::as_str),
            Some("https://i.ytimg.com/vi/abc/hqdefault.jpg?sqp=1")
        );
    }
}
