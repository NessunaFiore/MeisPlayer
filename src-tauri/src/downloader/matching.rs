//! Busca en YouTube Music la versión correcta y completa los datos con ella.

use crate::innertube::Client;
use crate::model::{Origin, Song, Track, TrackRef};

/// Palabras comparables: sin paréntesis, etiquetas de vídeo ni signos.
fn normalize(title: &str) -> String {
    const NOISE: [&str; 9] = [
        "official",
        "video",
        "audio",
        "lyrics",
        "lyric",
        "visualizer",
        "hd",
        "4k",
        "topic",
    ];
    let mut depth = 0u32;
    let plain: String = title
        .chars()
        .map(|c| match c {
            '(' | '[' => {
                depth += 1;
                ' '
            }
            ')' | ']' => {
                depth = depth.saturating_sub(1);
                ' '
            }
            c if depth == 0 && c.is_alphanumeric() => c,
            _ => ' ',
        })
        .collect();
    plain
        .to_lowercase()
        .split_whitespace()
        .filter(|w| !NOISE.contains(w))
        .collect::<Vec<_>>()
        .join(" ")
}

/// Parecido entre 0 y 1 por la subsecuencia común más larga.
fn similarity(a: &str, b: &str) -> f32 {
    let (a, b): (Vec<char>, Vec<char>) = (a.chars().collect(), b.chars().collect());
    if a.is_empty() || b.is_empty() {
        return 0.0;
    }
    let mut row = vec![0usize; b.len() + 1];
    for x in &a {
        let mut diagonal = 0;
        for (j, y) in b.iter().enumerate() {
            let above = row[j + 1];
            row[j + 1] = if x == y {
                diagonal + 1
            } else {
                above.max(row[j])
            };
            diagonal = above;
        }
    }
    (2 * row[b.len()]) as f32 / (a.len() + b.len()) as f32
}

/// Criterio de v5 para fiarse de un resultado.
fn reliable(song: &Song, title: &str, duration_ms: Option<u32>) -> bool {
    let (a, b) = (normalize(&song.title), normalize(title));
    let score = similarity(&a, &b);
    let contained =
        a.chars().count() >= 4 && b.chars().count() >= 4 && (a.contains(&b) || b.contains(&a));
    let gap = duration_ms
        .filter(|_| song.duration_ms > 0)
        .map(|d| d.abs_diff(song.duration_ms));
    // Un título parecido no basta si la duración es claramente otra.
    if gap.is_some_and(|g| g > 15_000) {
        return false;
    }
    score >= 0.8 || contained || (score >= 0.5 && gap.is_some_and(|g| g <= 3000))
}

/// Carátula a 544 px en lugar de la miniatura de la lista.
pub(super) fn larger(url: &str) -> String {
    match url.rsplit_once("=w") {
        Some((base, _)) => format!("{base}=w544-h544-l90-rj"),
        None => url.to_owned(),
    }
}

fn apply(song: &mut Song, found: &Track) {
    let TrackRef::Stream { video_id } = &found.source else {
        return;
    };
    let from_youtube = song.origin == Origin::Youtube;
    song.video_id = Some(video_id.clone());
    if song.artist.is_empty() || from_youtube {
        song.artist = found.artists.join(", ");
    }
    if song.album.is_empty() {
        song.album = found.album.clone().unwrap_or_default();
    }
    if from_youtube {
        song.title.clone_from(&found.title);
    }
    if song.cover_url.is_none() || from_youtube {
        song.cover_url = found
            .cover_url
            .as_deref()
            .map(larger)
            .or(song.cover_url.take());
    }
}

/// La versión fiable en YouTube Music, si la hay.
pub async fn find(client: &Client, song: &Song) -> Option<Track> {
    let query = format!("{} {}", song.artist, song.title);
    let found = match client.search_songs(query.trim()).await {
        Ok(found) => found,
        Err(error) => {
            tracing::warn!(code = error.code(), "no se pudo buscar en YouTube Music");
            return None;
        }
    };
    let near = found.iter().take(5).find(|t| {
        t.duration_ms
            .is_some_and(|d| d.abs_diff(song.duration_ms) < 10_000)
    });
    near.or_else(|| found.first())
        .filter(|t| reliable(song, &t.title, t.duration_ms))
        .cloned()
}

/// Completa la canción. Si no hay resultado fiable, se descargará por búsqueda.
pub async fn complete(client: &Client, song: &mut Song) {
    // De una lista de YouTube el vídeo ya es el pedido: solo se toman los datos.
    let fixed = song.video_id.clone();
    if let Some(track) = find(client, song).await {
        apply(song, &track);
    }
    if fixed.is_some() {
        song.video_id = fixed;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn trusts_close_titles_and_durations() {
        let wanted = Song {
            title: "Luz de Abril".to_owned(),
            duration_ms: 200_000,
            ..Song::default()
        };
        assert!(reliable(
            &wanted,
            "Luz de abril (Official Video)",
            Some(202_000)
        ));
        assert!(!reliable(&wanted, "Marea baja", Some(200_000)));
        assert!(!reliable(&wanted, "Luz de abril", Some(400_000)));
        assert_eq!(
            larger("https://a.test/x=w60-h60"),
            "https://a.test/x=w544-h544-l90-rj"
        );
    }
}
