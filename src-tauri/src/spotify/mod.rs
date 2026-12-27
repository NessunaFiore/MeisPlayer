mod api;
mod auth;
mod link;
mod public;

pub use auth::Account;
pub use link::parse;
pub use public::cover;

use serde::Serialize;
use ts_rs::TS;

use crate::error::{AppError, AppResult};
use crate::model::{ListRef, Song, SpotifyMode};

#[derive(Debug, Serialize, TS)]
#[serde(rename_all = "camelCase")]
#[ts(export)]
pub struct SpotifyPlaylist {
    pub id: String,
    pub name: String,
    pub tracks: u32,
    pub cover_url: Option<String>,
}

pub async fn playlists(
    http: &reqwest::Client,
    account: &Account,
) -> AppResult<Vec<SpotifyPlaylist>> {
    let token = account.access_token(http).await?;
    api::playlists(http, &token).await
}

/// Siempre por la API: hace falta la cuenta, sea cual sea el modo de descarga.
pub async fn playlist_songs(
    http: &reqwest::Client,
    account: &Account,
    id: &str,
) -> AppResult<Vec<Song>> {
    // El id va dentro de una dirección: solo letras y números.
    if !id.chars().all(|c| c.is_ascii_alphanumeric()) {
        return Err(AppError::InvalidInput("lista de Spotify"));
    }
    let token = account.access_token(http).await?;
    let resource = link::Resource {
        kind: link::Kind::Playlist,
        id: id.to_owned(),
    };
    api::songs(http, &token, &resource).await
}

/// Identidad de una lista en la biblioteca: la misma que al traerla desde la cuenta.
pub fn list_id(id: &str) -> String {
    format!("spotify:{id}")
}

/// La lista a la que apunta un enlace. Un álbum ya se agrupa solo en la biblioteca.
pub async fn list_of(
    http: &reqwest::Client,
    account: &Account,
    resource: &link::Resource,
) -> Option<ListRef> {
    if resource.kind != link::Kind::Playlist {
        return None;
    }
    let name = match public::name(http, &resource.url()).await {
        Some(name) => name,
        // Las privadas solo se ven con la cuenta.
        None => {
            let token = account.access_token(http).await.ok()?;
            api::playlist_name(http, &token, &resource.id).await.ok()?
        }
    };
    Some(ListRef {
        id: list_id(&resource.id),
        name,
    })
}

pub async fn songs(
    http: &reqwest::Client,
    account: &Account,
    resource: &link::Resource,
) -> AppResult<Vec<Song>> {
    if account.status().await.mode == SpotifyMode::Api {
        let token = account.access_token(http).await?;
        return api::songs(http, &token, resource).await;
    }
    public::songs(http, resource).await
}
