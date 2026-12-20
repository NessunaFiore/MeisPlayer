//! La tarjeta "Escuchando" que ve el resto.

use serde_json::{json, Value};

pub struct Card<'a> {
    pub title: &'a str,
    pub artist: &'a str,
    pub album: &'a str,
    pub cover: Option<&'a str>,
    pub lyric: Option<&'a str>,
    /// Inicio y fin en segundos Unix; solo mientras suena.
    pub span: Option<(u64, u64)>,
}

/// Discord exige entre 2 y 128 caracteres.
fn clip(text: &str) -> String {
    let mut out: String = text.trim().chars().take(128).collect();
    while out.chars().count() < 2 {
        out.push(' ');
    }
    out
}

/// `hidden`: texto genérico en lugar del título y el artista.
pub fn build(card: &Card, hidden: Option<&str>, fallback: &str) -> Value {
    let (details, state, image, caption) = match hidden {
        Some(generic) => (generic, "MeisPlayer", fallback, "MeisPlayer"),
        None => (
            card.title,
            card.lyric.filter(|l| !l.is_empty()).unwrap_or(card.artist),
            card.cover.unwrap_or(fallback),
            card.album,
        ),
    };
    let mut activity = json!({
        "type": 2,
        "details": clip(details),
        "state": clip(state),
        "assets": { "large_image": image, "large_text": clip(caption) },
    });
    if let Some((start, end)) = card.span {
        activity["timestamps"] = json!({ "start": start, "end": end });
    }
    activity
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hides_the_title_and_shows_the_lyric() {
        let card = Card {
            title: "Uno",
            artist: "Ana",
            album: "",
            cover: None,
            lyric: Some("la la"),
            span: Some((1, 9)),
        };
        let shown = build(&card, None, "logo");
        assert_eq!(shown["state"], "la la");
        assert_eq!(shown["timestamps"]["end"], 9);
        assert_eq!(build(&card, Some("Música"), "logo")["details"], "Música");
    }
}
