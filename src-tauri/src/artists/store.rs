//! Qué artistas tienen foto y cuáles faltan por buscar.

use std::collections::HashMap;

use rusqlite::{params, Connection, OptionalExtension};

use crate::error::AppResult;

/// Con foto se vuelve a mirar pasado este tiempo, por si hay una más reciente.
pub const REFRESH_S: i64 = 90 * 24 * 3600;
/// Sin foto se reintenta antes: puede que YouTube Music la añada.
pub const RETRY_S: i64 = 30 * 24 * 3600;
const BATCH: usize = 40;

/// Artistas de la biblioteca o escuchados en línea sin foto guardada o con la comprobación vencida.
/// Los más escuchados van primero: son los que se ven en Explorar.
pub fn pending(connection: &mut Connection, now: i64) -> AppResult<Vec<String>> {
    let mut statement = connection.prepare(
        "SELECT t.artist FROM (
             SELECT artist, max(plays) AS plays FROM (
                 SELECT DISTINCT artist, 0 AS plays FROM tracks
                 UNION ALL SELECT artist, count(*) FROM play_history GROUP BY artist)
             WHERE artist <> '' GROUP BY artist) t
         LEFT JOIN artist_photos p ON p.name = t.artist
         WHERE p.name IS NULL
            OR (p.file IS NOT NULL AND p.checked_at < ?1)
            OR (p.file IS NULL AND p.checked_at < ?2)
         ORDER BY p.name IS NOT NULL, t.plays DESC, t.artist LIMIT ?3",
    )?;
    let rows = statement.query_map(params![now - REFRESH_S, now - RETRY_S, BATCH as i64], |r| {
        r.get(0)
    })?;
    Ok(rows.collect::<Result<_, _>>()?)
}

/// Guarda el resultado. Con `file` vacío se conserva la foto anterior, si había.
/// Devuelve el archivo reemplazado, para borrarlo.
pub fn save(
    connection: &mut Connection,
    name: &str,
    file: Option<&str>,
    now: i64,
) -> AppResult<Option<String>> {
    let old: Option<String> = connection
        .query_row(
            "SELECT file FROM artist_photos WHERE name = ?1",
            [name],
            |r| r.get(0),
        )
        .optional()?
        .flatten();
    connection.execute(
        "INSERT INTO artist_photos(name, file, checked_at) VALUES(?1, ?2, ?3)
         ON CONFLICT(name) DO UPDATE SET file = coalesce(?2, file), checked_at = ?3",
        params![name, file, now],
    )?;
    Ok(old.filter(|previous| file.is_some_and(|new| new != previous)))
}

/// Nombre del artista -> archivo de su foto.
pub fn files(connection: &mut Connection) -> AppResult<HashMap<String, String>> {
    let mut statement =
        connection.prepare("SELECT name, file FROM artist_photos WHERE file IS NOT NULL")?;
    let rows = statement.query_map([], |r| Ok((r.get(0)?, r.get(1)?)))?;
    Ok(rows.collect::<Result<_, _>>()?)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn database() -> Connection {
        let connection = Connection::open_in_memory().expect("memoria");
        connection
            .execute_batch(
                "CREATE TABLE tracks(path TEXT PRIMARY KEY, artist TEXT NOT NULL);
                 CREATE TABLE play_history(id INTEGER PRIMARY KEY, artist TEXT NOT NULL);
                 CREATE TABLE artist_photos(name TEXT PRIMARY KEY, file TEXT, checked_at INTEGER NOT NULL);
                 INSERT INTO tracks VALUES('a', 'Ana'), ('b', 'Ana'), ('c', 'Beto'), ('d', '');",
            )
            .expect("tablas");
        connection
    }

    #[test]
    fn asks_once_per_artist_and_not_again_until_due() {
        let mut db = database();
        let now = 1_000_000_000;
        assert_eq!(pending(&mut db, now).expect("lista"), ["Ana", "Beto"]);
        save(&mut db, "Ana", Some("ana.jpg"), now).expect("guarda");
        save(&mut db, "Beto", None, now).expect("guarda");
        assert!(pending(&mut db, now + 10).expect("lista").is_empty());
        // Beto no tenía foto: se reintenta antes que la renovación de Ana.
        assert_eq!(
            pending(&mut db, now + RETRY_S + 1).expect("lista"),
            ["Beto"]
        );
        assert_eq!(
            pending(&mut db, now + REFRESH_S + 1).expect("lista"),
            ["Ana", "Beto"]
        );
    }

    #[test]
    fn also_asks_for_artists_heard_online_and_starts_with_the_most_played() {
        let mut db = database();
        db.execute_batch(
            "INSERT INTO play_history(artist) VALUES('Beto'), ('Carla'), ('Carla'), ('');",
        )
        .expect("historial");
        assert_eq!(
            pending(&mut db, 1).expect("lista"),
            ["Carla", "Beto", "Ana"]
        );
    }

    #[test]
    fn keeps_the_old_photo_when_nothing_new_is_found() {
        let mut db = database();
        save(&mut db, "Ana", Some("viejo.jpg"), 1).expect("guarda");
        assert_eq!(save(&mut db, "Ana", None, 2).expect("guarda"), None);
        assert_eq!(files(&mut db).expect("archivos")["Ana"], "viejo.jpg");
        assert_eq!(
            save(&mut db, "Ana", Some("nuevo.jpg"), 3)
                .expect("guarda")
                .as_deref(),
            Some("viejo.jpg")
        );
        assert_eq!(files(&mut db).expect("archivos")["Ana"], "nuevo.jpg");
    }
}
