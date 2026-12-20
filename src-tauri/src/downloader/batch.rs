//! La lista de descargas y su copia en disco.

use rusqlite::{params, Connection, OptionalExtension};

use crate::error::{AppError, AppResult};
use crate::model::{Batch, Job, JobStatus, Song};

/// Sustituye la lista (un enlace nuevo) o añade al final (búsqueda web).
pub fn add(batch: &mut Batch, songs: Vec<Song>, replace: bool) -> AppResult<()> {
    if replace {
        if batch.running {
            return Err(AppError::InvalidInput("hay una descarga en curso"));
        }
        batch.jobs.clear();
    }
    let mut id = batch.jobs.iter().map(|j| j.id).max().unwrap_or(0);
    batch.jobs.extend(songs.into_iter().map(|song| {
        id += 1;
        Job {
            id,
            song,
            selected: true,
            status: JobStatus::Pending,
            percent: 0,
            reason: None,
            path: None,
        }
    }));
    Ok(())
}

pub fn next(batch: &Batch) -> Option<u32> {
    batch
        .jobs
        .iter()
        .find(|j| j.selected && j.status == JobStatus::Pending)
        .map(|j| j.id)
}

/// Al empezar de nuevo, los fallos marcados se reintentan.
pub fn retry_failed(batch: &mut Batch) {
    for job in &mut batch.jobs {
        if job.selected && job.status == JobStatus::Failed {
            job.status = JobStatus::Pending;
            job.reason = None;
        }
    }
}

pub fn save(connection: &mut Connection, batch: &Batch) -> AppResult<()> {
    connection.execute(
        "INSERT OR REPLACE INTO download_batch(id, data) VALUES(1, ?1)",
        params![serde_json::to_string(batch)?],
    )?;
    Ok(())
}

/// Lo que quedó a medias vuelve a estar pendiente.
pub fn load(connection: &mut Connection) -> AppResult<Batch> {
    let text: Option<String> = connection
        .query_row("SELECT data FROM download_batch WHERE id = 1", [], |r| {
            r.get(0)
        })
        .optional()?;
    let mut batch: Batch = text
        .and_then(|t| serde_json::from_str(&t).ok())
        .unwrap_or_default();
    batch.running = false;
    batch.paused = false;
    for job in &mut batch.jobs {
        if matches!(job.status, JobStatus::Downloading | JobStatus::Converting) {
            job.status = JobStatus::Pending;
            job.percent = 0;
        }
    }
    Ok(batch)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn resumes_what_was_interrupted() {
        let mut connection = Connection::open_in_memory().expect("memoria");
        crate::db::migrate(&mut connection).expect("migración");
        let mut batch = Batch::default();
        add(&mut batch, vec![Song::default(), Song::default()], true).expect("add");
        batch.running = true;
        batch.jobs[0].status = JobStatus::Converting;
        assert!(add(&mut batch, vec![Song::default()], true).is_err());
        save(&mut connection, &batch).expect("save");
        let loaded = load(&mut connection).expect("load");
        assert!(!loaded.running);
        assert_eq!(next(&loaded), Some(1));
        assert_eq!(loaded.jobs[1].id, 2);
    }
}
