//! Canales disponibles en la cuenta con la que se inició sesión.

use serde_json::{json, Value};

use super::client::Client;
use super::parse::{collect, cover, first, text};
use crate::error::AppResult;
use crate::model::Profile;

impl Client {
    pub async fn profiles(&self) -> AppResult<Vec<Profile>> {
        let response = self.post("account/accounts_list", json!({}), true).await?;
        let mut found = parse(&response);
        if found.is_empty() {
            found = parse(&self.account_switcher().await?);
        }
        Ok(found)
    }
}

fn label(node: &Value) -> String {
    node["simpleText"]
        .as_str()
        .map_or_else(|| text(node), str::to_owned)
}

fn parse(response: &Value) -> Vec<Profile> {
    let mut items = Vec::new();
    collect(response, &["accountItem"], &mut items);
    items
        .into_iter()
        .filter_map(|(_, item)| {
            let name = label(&item["accountName"]);
            if name.is_empty() {
                return None;
            }
            let id = first(item, "pageId").and_then(Value::as_str);
            Some(Profile {
                id: id.unwrap_or_default().to_owned(),
                name,
                byline: label(&item["accountByline"]),
                photo_url: cover(&item["accountPhoto"]),
                selected: item["isSelected"].as_bool().unwrap_or(false),
            })
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_main_and_brand_channels() {
        let response = json!({ "contents": [
            { "accountItem": {
                "accountName": { "simpleText": "Ana" },
                "accountByline": { "simpleText": "ana@example.test" },
                "isSelected": true,
                "serviceEndpoint": { "supportedTokens": [] }
            } },
            { "accountItem": {
                "accountName": { "runs": [{ "text": "Ana Música" }] },
                "serviceEndpoint": { "supportedTokens": [{ "pageIdToken": { "pageId": "123" } }] }
            } }
        ] });
        let profiles = parse(&response);
        assert_eq!(profiles.len(), 2);
        assert_eq!((profiles[0].id.as_str(), profiles[0].selected), ("", true));
        assert_eq!(
            (profiles[1].id.as_str(), profiles[1].name.as_str()),
            ("123", "Ana Música")
        );
    }
}
