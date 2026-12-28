//! Elige en YouTube Music la foto del artista, sin adivinar: el nombre debe coincidir.

use crate::error::AppResult;
use crate::innertube::Client;
use crate::model::Collection;

/// Hosts de las imágenes de YouTube Music: nada fuera de ahí se descarga.
const HOSTS: [&str; 3] = ["googleusercontent.com", "ggpht.com", "ytimg.com"];

/// Solo letras y números, para comparar `Ana-María` con `ana maría`.
fn plain(text: &str) -> String {
    text.chars()
        .filter(|c| c.is_alphanumeric())
        .flat_map(char::to_lowercase)
        .collect()
}

/// `A, B`, `A & B` o `A feat. B`: el primero es el principal.
fn main_artist(name: &str) -> &str {
    let cut = [",", ";", " & ", " feat", " ft.", " x "]
        .iter()
        .filter_map(|sep| name.to_lowercase().find(sep))
        .min()
        .unwrap_or(name.len());
    name.get(..cut).unwrap_or(name).trim()
}

/// Imagen grande en lugar de la miniatura de la lista.
fn bigger(url: &str) -> Option<String> {
    let (host, rest) = url.strip_prefix("https://")?.split_once('/')?;
    if !HOSTS
        .iter()
        .any(|h| host == *h || host.ends_with(&format!(".{h}")))
    {
        return None;
    }
    Some(match rest.rsplit_once("=w") {
        Some((base, _)) => format!("https://{host}/{base}=w544-h544-l90-rj"),
        None => url.to_owned(),
    })
}

fn pick(found: Vec<Collection>, wanted: &[String]) -> Option<Collection> {
    found
        .into_iter()
        .filter(|c| matches!(c.kind, crate::model::CollectionKind::Artist))
        .find(|c| wanted.contains(&plain(&c.title)))
}

/// Su página en YouTube Music, con la foto en grande. De ahí sale también la de la biblioteca.
pub async fn artist(client: &Client, name: &str) -> AppResult<Option<Collection>> {
    let first = main_artist(name);
    let wanted = vec![plain(name), plain(first)];
    let mut queries = vec![name];
    if first != name {
        queries.push(first);
    }
    for query in queries {
        if let Some(mut found) = pick(client.search_artists(query).await?, &wanted) {
            found.cover_url = found.cover_url.as_deref().and_then(bigger);
            return Ok(Some(found));
        }
    }
    Ok(None)
}

pub async fn photo_url(client: &Client, name: &str) -> AppResult<Option<String>> {
    Ok(artist(client, name).await?.and_then(|c| c.cover_url))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::model::CollectionKind;

    fn entry(title: &str, cover: &str) -> Collection {
        Collection {
            id: "x".to_owned(),
            params: None,
            kind: CollectionKind::Artist,
            title: title.to_owned(),
            subtitle: String::new(),
            cover_url: Some(cover.to_owned()),
        }
    }

    #[test]
    fn matches_the_name_and_not_a_lookalike() {
        let found = vec![
            entry(
                "Ana Maria Cover Band",
                "https://lh3.googleusercontent.com/a=w60-h60",
            ),
            entry(
                "Ana-María",
                "https://lh3.googleusercontent.com/b=w226-h226-l90-rj",
            ),
        ];
        let wanted = vec![plain("ana maría")];
        assert_eq!(
            pick(found.clone(), &wanted)
                .and_then(|c| c.cover_url)
                .as_deref()
                .and_then(bigger)
                .as_deref(),
            Some("https://lh3.googleusercontent.com/b=w544-h544-l90-rj")
        );
        assert!(pick(found, &[plain("Beto")]).is_none());
    }

    #[test]
    fn only_trusted_hosts_and_main_artist() {
        assert_eq!(bigger("https://evil.test/a=w60-h60"), None);
        assert_eq!(bigger("http://lh3.googleusercontent.com/a"), None);
        assert_eq!(main_artist("Ana & Beto"), "Ana");
        assert_eq!(main_artist("Ana, Beto"), "Ana");
        assert_eq!(main_artist("Ana"), "Ana");
    }
}
