//! Which settings the user changed here since the last round.

use rusqlite::{Connection, OptionalExtension};
use serde_json::Value;

use super::local::{Local, Now, SETTINGS};
use super::stamp::Stamp;
use super::state::Setting;
use crate::error::AppResult;

/// On the first round (`joining`) this device only adds what the group does not have.
/// A change is judged against what the database had before, not against the group: a value that
/// arrived but could not be saved must not go back as news.
pub fn capture_settings(
    db: &Connection,
    local: &mut Local,
    now: &Now,
    joining: bool,
) -> AppResult<()> {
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
        match local.shared.settings.get_mut(key) {
            None => {
                // Without a count: whatever the user really chose on another device wins.
                let stamp = if joining {
                    Stamp::default()
                } else {
                    Stamp::new(&now.device, now.at)
                };
                let setting = Setting {
                    stamp,
                    value: value.clone(),
                };
                local.shared.settings.insert(key.to_owned(), setting);
            }
            Some(agreed) if !joining && touched && agreed.value != value => {
                agreed.value = value.clone();
                agreed.stamp.touch(&now.device, now.at);
            }
            Some(_) => {}
        }
        local.seen.insert(key.to_owned(), value);
    }
    Ok(())
}
