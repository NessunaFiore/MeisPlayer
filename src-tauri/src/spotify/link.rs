//! Reconoce enlaces y URI de Spotify.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Kind {
    Track,
    Album,
    Playlist,
}

impl Kind {
    pub fn path(self) -> &'static str {
        match self {
            Self::Track => "track",
            Self::Album => "album",
            Self::Playlist => "playlist",
        }
    }

    fn parse(text: &str) -> Option<Self> {
        match text.to_ascii_lowercase().as_str() {
            "track" => Some(Self::Track),
            "album" => Some(Self::Album),
            "playlist" => Some(Self::Playlist),
            _ => None,
        }
    }
}

#[derive(Debug, PartialEq, Eq)]
pub struct Resource {
    pub kind: Kind,
    pub id: String,
}

impl Resource {
    pub fn url(&self) -> String {
        format!("https://open.spotify.com/{}/{}", self.kind.path(), self.id)
    }
}

fn resource(kind: &str, id: &str) -> Option<Resource> {
    let valid = !id.is_empty() && id.chars().all(|c| c.is_ascii_alphanumeric());
    Some(Resource {
        kind: Kind::parse(kind)?,
        id: valid.then(|| id.to_owned())?,
    })
}

pub fn parse(input: &str) -> Option<Resource> {
    let clean = input.trim().split(['?', '#']).next()?;
    if let Some(uri) = clean.strip_prefix("spotify:") {
        let (kind, id) = uri.split_once(':')?;
        return resource(kind, id);
    }
    let rest = clean
        .trim_start_matches("https://")
        .trim_start_matches("http://");
    let (host, path) = rest.split_once('/')?;
    if !["open.spotify.com", "www.spotify.com"].contains(&host.to_ascii_lowercase().as_str()) {
        return None;
    }
    let mut parts = path.split('/').filter(|p| !p.is_empty());
    let mut kind = parts.next()?;
    if kind.starts_with("intl-") {
        kind = parts.next()?;
    }
    resource(kind, parts.next()?)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_uris_and_localised_links() {
        let track = parse("https://open.spotify.com/intl-es/track/4uLU6?si=1").expect("track");
        assert_eq!((track.kind, track.id.as_str()), (Kind::Track, "4uLU6"));
        assert_eq!(parse("spotify:album:abc").expect("album").kind, Kind::Album);
        assert!(parse("https://evil.test/track/abc").is_none());
        assert!(parse("https://open.spotify.com/artist/abc").is_none());
        assert!(parse("https://open.spotify.com/track/a%2F..").is_none());
    }
}
