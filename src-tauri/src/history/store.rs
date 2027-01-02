//! Historial local de escucha. Se puede desactivar y borrar desde Ajustes.

use rusqlite::{params, Connection};

use crate::error::AppResult;
use crate::model::Track;

/// Entradas que se conservan como máximo.
const KEEP: u32 = 2000;
const KEEP_SKIPS: u32 = 500;

pub fn record(connection: &mut Connection, track: &Track) -> AppResult<()> {
    let artist = track.artists.first().cloned().unwrap_or_default();
    connection.execute(
        "INSERT INTO play_history(track_id, artist, track, played_at)
         VALUES(?1, ?2, ?3, unixepoch())",
        params![track.id, artist, serde_json::to_string(track)?],
    )?;
    connection.execute(
        "DELETE FROM play_history WHERE id NOT IN
         (SELECT id FROM play_history ORDER BY played_at DESC, id DESC LIMIT ?1)",
        [KEEP],
    )?;
    Ok(())
}

/// A song left before it counted as heard.
pub fn skip(connection: &mut Connection, track: &Track) -> AppResult<()> {
    connection.execute(
        "INSERT INTO skips(track_id, track, skipped_at) VALUES(?1, ?2, unixepoch())",
        params![track.id, serde_json::to_string(track)?],
    )?;
    connection.execute(
        "DELETE FROM skips WHERE id NOT IN
         (SELECT id FROM skips ORDER BY skipped_at DESC, id DESC LIMIT ?1)",
        [KEEP_SKIPS],
    )?;
    Ok(())
}

pub fn count(connection: &mut Connection) -> AppResult<u32> {
    Ok(connection.query_row("SELECT count(*) FROM play_history", [], |r| r.get(0))?)
}

pub fn clear(connection: &mut Connection) -> AppResult<()> {
    connection.execute("DELETE FROM play_history", [])?;
    connection.execute("DELETE FROM skips", [])?;
    Ok(())
}

/// Resumen de escuchas por canción en un año dado (o trimestre `1..=4`) para Wrapped.
pub fn year_summary(
    connection: &mut Connection,
    year: i32,
    quarter: u8,
) -> AppResult<Vec<(Track, u32, u64)>> {
    let mut statement = connection.prepare(
        "SELECT track, COUNT(*) AS plays
         FROM play_history
         WHERE NOT received
           AND CAST(strftime('%Y', played_at, 'unixepoch', 'localtime') AS INTEGER) = ?1
           AND (?2 = 0 OR (((CAST(strftime('%m', played_at, 'unixepoch', 'localtime') AS INTEGER) - 1) / 3) + 1) = ?2)
         GROUP BY track_id
         ORDER BY plays DESC, MAX(id) DESC
         LIMIT 400",
    )?;
    let rows = statement.query_map(params![year, i32::from(quarter)], |row| {
        Ok((row.get::<_, String>(0)?, row.get::<_, u32>(1)?))
    })?;
    let mut out = Vec::new();
    for row in rows {
        let (json, plays) = row?;
        if let Ok(track) = serde_json::from_str::<Track>(&json) {
            let dur = u64::from(track.duration_ms.unwrap_or(180_000));
            out.push((track, plays, dur.saturating_mul(u64::from(plays))));
        }
    }
    Ok(out)
}

/// Año actual en hora local según SQLite (sin dependencias extra).
pub fn current_year_and_month(connection: &mut Connection) -> AppResult<(i32, u32)> {
    let (year, month): (i32, u32) = connection.query_row(
        "SELECT CAST(strftime('%Y', 'now', 'localtime') AS INTEGER),
                CAST(strftime('%m', 'now', 'localtime') AS INTEGER)",
        [],
        |r| Ok((r.get(0)?, r.get(1)?)),
    )?;
    Ok((year, month))
}

/// Canciones distintas escuchadas recientemente, de la más nueva a la más antigua.
pub fn recent_tracks(connection: &mut Connection, limit: u32) -> AppResult<Vec<Track>> {
    let mut statement = connection.prepare(
        "SELECT track, max(played_at) AS last FROM play_history
         GROUP BY track_id ORDER BY last DESC, max(id) DESC LIMIT ?1",
    )?;
    let rows = statement.query_map([limit], |row| row.get::<_, String>(0))?;
    let mut out = Vec::new();
    for row in rows {
        if let Ok(track) = serde_json::from_str::<Track>(&row?) {
            out.push(track);
        }
    }
    Ok(out)
}
