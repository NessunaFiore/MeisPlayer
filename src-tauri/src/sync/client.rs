//! The server only stores one opaque copy per device.

use std::collections::BTreeMap;
use std::sync::atomic::{AtomicI64, Ordering};
use std::time::Duration;

use reqwest::{Method, StatusCode};
use serde::Deserialize;

use super::keys::Keys;
use super::watch::DAY;
use crate::error::{AppError, AppResult};
use crate::net::SERVER;

/// A stalled request would hold up every later round.
const PATIENCE: Duration = Duration::from_secs(20);
const MINUTE: i64 = 60_000;
/// What Cloudflare answers once the free requests of the day are used up.
const OUT_OF_QUOTA: &str = "1027";

pub struct Client {
    pub http: reqwest::Client,
    pub base: String,
    /// The server asked for a rest until then. Insisting would only use up more.
    rest: AtomicI64,
}

/// Another device's copy; without `data` when it is the one already seen.
#[derive(Deserialize)]
pub struct Slot {
    pub device: String,
    pub rev: u64,
    #[serde(default)]
    pub data: Option<String>,
}

#[derive(Deserialize)]
pub struct Reply {
    /// Number of this device's copy; 0 when the server has none.
    pub mine: u64,
    pub slots: Vec<Slot>,
}

fn network(error: reqwest::Error) -> AppError {
    AppError::Network(error.without_url().to_string())
}

/// Until when to leave the server alone.
fn rest_after(status: StatusCode, body: &str, now: i64) -> Option<i64> {
    match status {
        // The quota comes back at 00:00 UTC.
        StatusCode::TOO_MANY_REQUESTS if body.contains(OUT_OF_QUOTA) => {
            Some((now.div_euclid(DAY) + 1) * DAY)
        }
        StatusCode::TOO_MANY_REQUESTS => Some(now + 2 * MINUTE),
        status if status.is_server_error() => Some(now + 60 * MINUTE),
        _ => None,
    }
}

impl Client {
    pub fn new(http: reqwest::Client) -> Self {
        Self {
            http,
            base: SERVER.to_owned(),
            rest: AtomicI64::new(0),
        }
    }

    /// `wrangler dev`: tests never reach the published server.
    #[cfg(test)]
    pub fn local() -> Self {
        Self {
            base: "http://127.0.0.1:8787".to_owned(),
            ..Self::new(reqwest::Client::new())
        }
    }

    pub fn resting(&self, now: i64) -> bool {
        now < self.rest.load(Ordering::Relaxed)
    }

    pub fn rest(&self) -> i64 {
        self.rest.load(Ordering::Relaxed)
    }

    async fn ask(
        &self,
        method: Method,
        keys: &Keys,
        device: &str,
        seen: &BTreeMap<String, u64>,
        body: String,
        now: i64,
    ) -> AppResult<reqwest::Response> {
        let url = format!("{}/vaults/{}/slots/{device}", self.base, keys.vault);
        let seen: Vec<String> = seen.iter().map(|(d, rev)| format!("{d}:{rev}")).collect();
        let request = self
            .http
            .request(method, url)
            .timeout(PATIENCE)
            .bearer_auth(&keys.token)
            .header("X-Seen", seen.join(","))
            .body(body);
        let response = request.send().await.map_err(network)?;
        let status = response.status();
        if status.is_success() || status == StatusCode::NOT_FOUND {
            return Ok(response);
        }
        let text = response.text().await.unwrap_or_default();
        if let Some(until) = rest_after(status, &text, now) {
            self.rest.store(until, Ordering::Relaxed);
            return Err(AppError::RateLimited);
        }
        Err(AppError::Network(format!("sync server answered {status}")))
    }

    /// The whole sync in one request: leaves `copy`, if there is one, and brings what is not in `seen`.
    pub async fn exchange(
        &self,
        keys: &Keys,
        device: &str,
        seen: &BTreeMap<String, u64>,
        copy: Option<String>,
        now: i64,
    ) -> AppResult<Reply> {
        let body = copy.unwrap_or_default();
        let response = self
            .ask(Method::POST, keys, device, seen, body, now)
            .await?;
        response.json().await.map_err(network)
    }

    /// The last word of a mailbox: from here on it only answers with this notice, and nobody,
    /// not even who still has its old key, can change or erase it.
    pub async fn close(
        &self,
        keys: &Keys,
        device: &str,
        notice: String,
        now: i64,
    ) -> AppResult<()> {
        let none = BTreeMap::new();
        self.ask(Method::PUT, keys, device, &none, notice, now)
            .await?;
        Ok(())
    }

    pub async fn delete(&self, keys: &Keys, device: &str, now: i64) -> AppResult<()> {
        let none = BTreeMap::new();
        self.ask(Method::DELETE, keys, device, &none, String::new(), now)
            .await?;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn without_quota_it_waits_for_the_next_day() {
        let noon = 10 * DAY + DAY / 2;
        let limited = StatusCode::TOO_MANY_REQUESTS;
        assert_eq!(
            rest_after(limited, "error code: 1027", noon),
            Some(11 * DAY)
        );
        assert_eq!(rest_after(limited, "fast", noon), Some(noon + 2 * MINUTE));
        let busy = rest_after(StatusCode::SERVICE_UNAVAILABLE, "busy", noon);
        assert_eq!(busy, Some(noon + 60 * MINUTE));
        assert_eq!(rest_after(StatusCode::CONFLICT, "", noon), None);
    }
}
