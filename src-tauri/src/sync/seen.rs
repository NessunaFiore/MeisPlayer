//! Which settings the user changed here since the last round.

use rusqlite::{Connection, OptionalExtension};
use serde_json::Value;

use super::local::{Local, SETTINGS};
use super::state::Setting;
use crate::error::AppResult;

/// `at` is `None` on the first round: then this device only adds what the group does not have.
/// A change is judged against what the database had before, not against the group: a value that
/// arrived but could not be saved must not go back as news.
pub fn capture_settings(db: &Connection, local: &mut Local, at: Option<i64>) -> AppResult<()> {
    for key in SETTINGS {
        let raw: Option<String> = db
            .query_row("SELECT value FROM settings WHERE key = ?1", [key], |r| {
                r.get(0)
            })
            .optional()?;
        let Some(value) = raw.and_then(|raw| serde_json::from_str::<Value>(&raw).ok()) else {
            continue;
        };
        let touched = local.seen.get(key) != Some(&value);
        let news = match local.shared.settings.get(key) {
            None => true,
            Some(agreed) => at.is_some() && touched && agreed.value != value,
        };
        if news {
            let at = at.unwrap_or(0);
            let setting = Setting {
                at,
                value: value.clone(),
            };
            local.shared.settings.insert(key.to_owned(), setting);
        }
        local.seen.insert(key.to_owned(), value);
    }
    Ok(())
}
