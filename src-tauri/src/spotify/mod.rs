mod api;
mod auth;
mod link;
mod public;

pub use auth::Account;
pub use link::parse;
pub use public::cover;

use crate::error::AppResult;
use crate::model::{Song, SpotifyMode};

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
