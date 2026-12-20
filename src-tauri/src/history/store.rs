//! Historial local de escucha. Se puede desactivar y borrar desde Ajustes.

use rusqlite::{params, Connection};

use crate::error::AppResult;
use crate::model::Track;

/// Entradas que se conservan como máximo.
const KEEP: u32 = 2000;

pub fn record(connection: &mut Connection, track: &Track) -> AppResult<()> {
    let artist = track.artists.first().cloned().unwrap_or_default();
    connection.execute(
        "INSERT INTO play_history(track_id, artist, track, played_at)
         VALUES(?1, ?2, ?3, unixepoch())",
        params![track.id, artist, serde_json::to_string(track)?],
    )?;
    connection.execute(
        "DELETE FROM play_history WHERE id <= (SELECT max(id) FROM play_history) - ?1",
        [KEEP],
    )?;
    Ok(())
}

pub fn count(connection: &mut Connection) -> AppResult<u32> {
    Ok(connection.query_row("SELECT count(*) FROM play_history", [], |r| r.get(0))?)
}

pub fn clear(connection: &mut Connection) -> AppResult<()> {
    connection.execute("DELETE FROM play_history", [])?;
    Ok(())
}
