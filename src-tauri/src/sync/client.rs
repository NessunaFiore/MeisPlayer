//! The server only stores one opaque blob per device.

use std::time::Duration;

use reqwest::StatusCode;
use serde::Deserialize;

use super::keys::Keys;
use crate::error::{AppError, AppResult};

/// Same host as the online party. A debug build talks to `wrangler dev` so nothing leaves the machine.
const SERVER: &str = if cfg!(debug_assertions) {
    "http://127.0.0.1:8787"
} else {
    "https://meisplayer-party.raiversawada.workers.dev"
};

/// A stalled request would hold up every later round.
const PATIENCE: Duration = Duration::from_secs(20);

pub struct Client {
    pub http: reqwest::Client,
    pub base: String,
}

/// A device with something stored; `rev` and `updated` change when it writes.
#[derive(Deserialize)]
pub struct Slot {
    pub device: String,
    #[serde(default)]
    pub rev: u64,
    #[serde(default)]
    pub updated: i64,
}

#[derive(Deserialize)]
struct Listing {
    slots: Vec<Slot>,
}

fn network(error: reqwest::Error) -> AppError {
    AppError::Network(error.without_url().to_string())
}

fn accepted(response: reqwest::Response) -> AppResult<reqwest::Response> {
    match response.status() {
        status if status.is_success() => Ok(response),
        StatusCode::TOO_MANY_REQUESTS => Err(AppError::RateLimited),
        status => Err(AppError::Network(format!("sync server answered {status}"))),
    }
}

impl Client {
    pub fn new(http: reqwest::Client) -> Self {
        Self {
            http,
            base: SERVER.to_owned(),
        }
    }

    fn request(
        &self,
        method: reqwest::Method,
        keys: &Keys,
        device: &str,
    ) -> reqwest::RequestBuilder {
        let slot = if device.is_empty() {
            String::new()
        } else {
            format!("/{device}")
        };
        let url = format!("{}/vaults/{}/slots{slot}", self.base, keys.vault);
        self.http
            .request(method, url)
            .timeout(PATIENCE)
            .bearer_auth(&keys.token)
    }

    /// Devices with something stored. A group nobody wrote to yet has none.
    pub async fn devices(&self, keys: &Keys) -> AppResult<Vec<Slot>> {
        let response = self
            .request(reqwest::Method::GET, keys, "")
            .send()
            .await
            .map_err(network)?;
        if response.status() == StatusCode::NOT_FOUND {
            return Ok(Vec::new());
        }
        let listing: Listing = accepted(response)?.json().await.map_err(network)?;
        Ok(listing.slots)
    }

    /// `None` when the device has nothing any more.
    pub async fn get(&self, keys: &Keys, device: &str) -> AppResult<Option<String>> {
        let response = self
            .request(reqwest::Method::GET, keys, device)
            .send()
            .await
            .map_err(network)?;
        if response.status() == StatusCode::NOT_FOUND {
            return Ok(None);
        }
        let text = accepted(response)?.text().await.map_err(network)?;
        Ok(Some(text))
    }

    pub async fn put(&self, keys: &Keys, device: &str, sealed: String) -> AppResult<()> {
        let request = self
            .request(reqwest::Method::PUT, keys, device)
            .body(sealed);
        accepted(request.send().await.map_err(network)?)?;
        Ok(())
    }

    pub async fn delete(&self, keys: &Keys, device: &str) -> AppResult<()> {
        let response = self
            .request(reqwest::Method::DELETE, keys, device)
            .send()
            .await
            .map_err(network)?;
        if response.status() != StatusCode::NOT_FOUND {
            accepted(response)?;
        }
        Ok(())
    }
}
