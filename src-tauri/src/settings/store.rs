//! Ajustes como filas clave/valor JSON.

use rusqlite::{params, Connection};
use serde_json::{Map, Value};

use crate::error::{AppError, AppResult};
use crate::model::{Settings, SettingsPatch};

pub fn load(connection: &mut Connection) -> AppResult<Settings> {
    let mut statement = connection.prepare("SELECT key, value FROM settings")?;
    let rows = statement.query_map([], |row| {
        Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?))
    })?;
    let mut map = to_map(&Settings::default())?;
    for row in rows {
        let (key, raw) = row?;
        let Ok(value) = serde_json::from_str::<Value>(&raw) else {
            continue;
        };
        let mut candidate = map.clone();
        candidate.insert(key, value);
        // Un valor guardado que ya no es válido no invalida el resto.
        if serde_json::from_value::<Settings>(Value::Object(candidate.clone())).is_ok() {
            map = candidate;
        }
    }
    Ok(serde_json::from_value(Value::Object(map))?)
}

pub fn patch(connection: &mut Connection, changes: SettingsPatch) -> AppResult<Settings> {
    let transaction = connection.transaction()?;
    write(&transaction, changes)?;
    transaction.commit()?;
    load(connection)
}

/// Validates and saves without a transaction of its own, for callers that already hold one.
pub fn write(connection: &Connection, mut changes: SettingsPatch) -> AppResult<()> {
    changes.cache_limit_mb = changes.cache_limit_mb.map(crate::cache::clamp_limit_mb);
    for color in [&changes.custom_primary, &changes.custom_secondary]
        .into_iter()
        .flatten()
    {
        if !is_hex_color(color) {
            return Err(AppError::InvalidInput("color"));
        }
    }
    for (key, value) in to_map(&changes)? {
        if value.is_null() {
            continue;
        }
        connection.execute(
            "INSERT INTO settings(key, value) VALUES(?1, ?2)
             ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            params![key, value.to_string()],
        )?;
    }
    Ok(())
}

fn to_map<T: serde::Serialize>(value: &T) -> AppResult<Map<String, Value>> {
    match serde_json::to_value(value)? {
        Value::Object(map) => Ok(map),
        _ => Err(AppError::Internal("se esperaba un objeto".to_owned())),
    }
}

fn is_hex_color(text: &str) -> bool {
    text.len() == 7 && text.starts_with('#') && text.chars().skip(1).all(|c| c.is_ascii_hexdigit())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::model::ThemeId;

    fn database() -> Connection {
        let mut connection = Connection::open_in_memory().expect("memoria");
        crate::db::migrate(&mut connection).expect("migración");
        connection
    }

    #[test]
    fn patch_persists_only_given_fields() {
        let mut connection = database();
        let changes = SettingsPatch {
            theme: Some(ThemeId::Amoled),
            ..SettingsPatch::default()
        };
        let saved = patch(&mut connection, changes).expect("patch");
        assert_eq!(saved.theme, ThemeId::Amoled);
        assert_eq!(saved.language, None);
        assert_eq!(load(&mut connection).expect("load"), saved);
    }

    #[test]
    fn rejects_bad_colors_and_ignores_corrupt_rows() {
        let mut connection = database();
        let changes = SettingsPatch {
            custom_primary: Some("red".to_owned()),
            ..SettingsPatch::default()
        };
        assert!(patch(&mut connection, changes).is_err());
        connection
            .execute("INSERT INTO settings VALUES('theme', '\"nope\"')", [])
            .expect("insert");
        // Ajuste retirado que sigue guardado en instalaciones anteriores.
        connection
            .execute("INSERT INTO settings VALUES('glass', '60')", [])
            .expect("insert");
        assert_eq!(load(&mut connection).expect("load"), Settings::default());
    }
}
