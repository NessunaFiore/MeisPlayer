//! Importa los datos de la versión 5 una sola vez. Los archivos de origen solo se
//! leen: se trabaja sobre una copia temporal de la base.

mod downloads_json;
mod library_db;
mod playlists_json;

use std::path::Path;

use rusqlite::{Connection, OptionalExtension};

use crate::error::AppResult;

const MARK: &str = "legacy_migrated";

fn done(connection: &mut Connection) -> AppResult<bool> {
    let row: Option<String> = connection
        .query_row("SELECT value FROM settings WHERE key = ?1", [MARK], |r| {
            r.get(0)
        })
        .optional()?;
    Ok(row.is_some())
}

/// `data` es la carpeta de datos, compartida por ambas versiones.
pub fn run(connection: &mut Connection, data: &Path, scratch: &Path) -> AppResult<()> {
    downloads_json::import(connection, &data.join("download_history.json"))?;
    if done(connection)? {
        return Ok(());
    }
    library_db::import(connection, &data.join("library.db"), scratch)?;
    playlists_json::import(connection, &data.join("playlists.json"))?;
    connection.execute(
        "INSERT OR REPLACE INTO settings(key, value) VALUES(?1, 'true')",
        [MARK],
    )?;
    Ok(())
}

#[cfg(test)]
mod tests;
