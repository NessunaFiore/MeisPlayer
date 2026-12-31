//! La lista de descargas y su copia en disco.

use std::sync::atomic::{AtomicBool, Ordering};

use rusqlite::{params, Connection, OptionalExtension};

use crate::error::{AppError, AppResult};
use crate::model::{Batch, DownloadOptions, Job, JobStatus, ListRef, Song};

fn same(job: &Job, song: &Song) -> bool {
    let link = !song.link.is_empty() && job.song.link == song.link;
    link || (song.video_id.is_some() && job.song.video_id == song.video_id)
}

/// Lo nuevo va encima de lo que ya había, en su orden. Una canción repetida sube en vez de salir dos veces.
/// Con `direct` baja ya, sin esperar al resto de la lista.
pub fn add(batch: &mut Batch, songs: Vec<Song>, list: Option<&ListRef>, direct: bool) {
    let mut id = batch.jobs.iter().map(|j| j.id).max().unwrap_or(0);
    let mut new: Vec<Job> = Vec::new();
    for song in songs {
        if new.iter().any(|job| same(job, &song)) {
            continue;
        }
        let working = |job: &Job| {
            matches!(job.status, JobStatus::Downloading | JobStatus::Converting) && same(job, &song)
        };
        // La que está bajando se queda donde está.
        if batch.jobs.iter().any(working) {
            continue;
        }
        let asked = |job: &Job| job.direct && job.status == JobStatus::Pending && same(job, &song);
        let direct = direct || batch.jobs.iter().any(asked);
        batch.jobs.retain(|job| !same(job, &song));
        id += 1;
        new.push(Job {
            id,
            song,
            list: list.cloned(),
            selected: true,
            direct,
            status: JobStatus::Pending,
            percent: 0,
            reason: None,
            path: None,
        });
    }
    batch.jobs.splice(0..0, new);
}

pub fn clear(batch: &mut Batch) -> AppResult<()> {
    if batch.running {
        return Err(AppError::InvalidInput("hay una descarga en curso"));
    }
    batch.jobs.clear();
    Ok(())
}

/// Las que aún le tocan a la descarga en curso.
pub fn waiting(batch: &Batch) -> impl Iterator<Item = &Job> {
    batch.jobs.iter().filter(|j| {
        let open = !matches!(
            j.status,
            JobStatus::Done | JobStatus::Skipped | JobStatus::Failed
        );
        open && j.selected && (j.direct || !batch.direct)
    })
}

/// Bajan en el orden en que se pidieron, aunque lo nuevo se vea arriba.
pub fn next(batch: &Batch) -> Option<u32> {
    waiting(batch)
        .filter(|j| j.status == JobStatus::Pending)
        .map(|j| j.id)
        .min()
}

/// Descargada, o ya estaba en la carpeta: completada y sin marcar.
pub fn complete(job: &mut Job) {
    job.status = JobStatus::Done;
    job.selected = false;
}

/// Marca o desmarca. Las completadas se quedan sin marcar.
pub fn select(batch: &mut Batch, ids: &[u32], selected: bool) {
    let chosen = |job: &&mut Job| ids.contains(&job.id) && job.status != JobStatus::Done;
    for job in batch.jobs.iter_mut().filter(chosen) {
        job.selected = selected;
    }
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

/// Anota lo pedido. Verdadero si hay que arrancar quien descargue.
pub fn request(
    batch: &mut Batch,
    options: DownloadOptions,
    songs: Option<Vec<Song>>,
    stop: &AtomicBool,
) -> bool {
    let idle = !batch.running;
    // Si se había pulsado detener, esto empieza de cero con quien sigue en marcha.
    let stopping = stop.swap(false, Ordering::AcqRel);
    if idle || stopping {
        batch.options = options;
        batch.running = true;
        batch.paused = false;
        batch.direct = songs.is_some();
    }
    match songs {
        Some(songs) => add(batch, songs, None, true),
        None => {
            batch.direct = false;
            retry_failed(batch);
        }
    }
    idle
}

/// Cierra la ronda. Verdadero si todavía queda trabajo.
pub fn finish(batch: &mut Batch, stop: &AtomicBool, broken: bool) -> bool {
    let stopped = broken || stop.load(Ordering::Acquire);
    let more = !stopped && next(batch).is_some();
    if !more {
        (batch.running, batch.paused, batch.direct) = (false, false, false);
    }
    more
}

/// La canción en curso no se pudo terminar de anotar.
pub fn abort(batch: &mut Batch, id: u32, reason: &str) {
    let working = |j: &&mut Job| {
        j.id == id && matches!(j.status, JobStatus::Downloading | JobStatus::Converting)
    };
    if let Some(job) = batch.jobs.iter_mut().find(working) {
        job.status = JobStatus::Failed;
        job.reason = Some(reason.to_owned());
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
    batch.direct = false;
    for job in &mut batch.jobs {
        if matches!(job.status, JobStatus::Downloading | JobStatus::Converting) {
            job.status = JobStatus::Pending;
            job.percent = 0;
        }
        if matches!(job.status, JobStatus::Done | JobStatus::Skipped) {
            complete(job);
        }
    }
    Ok(batch)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn direct_songs_do_not_wake_the_rest_of_the_list() {
        let song = |id: &str| Song {
            video_id: Some(id.to_owned()),
            ..Song::default()
        };
        let mut batch = Batch::default();
        add(&mut batch, vec![song("a"), song("b")], None, false);
        select(&mut batch, &[2], false);
        add(
            &mut batch,
            vec![song("b"), song("c"), song("c")],
            None,
            true,
        );
        let shown: Vec<_> = batch.jobs.iter().map(|j| j.id).collect();
        assert_eq!(shown, [3, 4, 1]);
        batch.direct = true;
        for expected in [Some(3), Some(4), None] {
            assert_eq!(next(&batch), expected);
            if let Some(job) = batch.jobs.iter_mut().find(|j| Some(j.id) == expected) {
                complete(job);
            }
        }
        batch.direct = false;
        assert_eq!(next(&batch), Some(1));
    }

    #[test]
    fn new_songs_go_above_the_completed_ones() {
        let song = |link: &str| Song {
            link: link.to_owned(),
            ..Song::default()
        };
        let mut batch = Batch::default();
        add(&mut batch, vec![song("a"), song("b")], None, false);
        batch.jobs.iter_mut().for_each(complete);
        select(&mut batch, &[1, 2], true);
        assert!(batch.jobs.iter().all(|j| !j.selected));
        // Pedir otra vez una completada la sube, pendiente.
        add(&mut batch, vec![song("c"), song("b")], None, false);
        let links: Vec<_> = batch.jobs.iter().map(|j| j.song.link.as_str()).collect();
        assert_eq!(links, ["c", "b", "a"]);
        assert_eq!(next(&batch), Some(3));
        // La que está bajando no se toca.
        batch.jobs[0].status = JobStatus::Downloading;
        add(&mut batch, vec![song("c")], None, false);
        assert_eq!((batch.jobs.len(), batch.jobs[0].id), (3, 3));
    }

    #[test]
    fn resumes_what_was_interrupted() {
        let mut connection = Connection::open_in_memory().expect("memoria");
        crate::db::migrate(&mut connection).expect("migración");
        let mut batch = Batch::default();
        add(
            &mut batch,
            vec![Song::default(), Song::default()],
            None,
            false,
        );
        batch.running = true;
        batch.jobs[0].status = JobStatus::Converting;
        assert!(clear(&mut batch).is_err());
        save(&mut connection, &batch).expect("save");
        let loaded = load(&mut connection).expect("load");
        assert!(!loaded.running);
        assert_eq!(next(&loaded), Some(1));
        assert_eq!(loaded.jobs[1].id, 2);
    }

    fn asked(id: &str) -> Option<Vec<Song>> {
        Some(vec![Song {
            video_id: Some(id.to_owned()),
            ..Song::default()
        }])
    }

    #[test]
    fn songs_asked_while_stopping_are_downloaded() {
        let stop = AtomicBool::new(false);
        let mut batch = Batch::default();
        assert!(request(
            &mut batch,
            DownloadOptions::default(),
            asked("a"),
            &stop
        ));
        batch.jobs[0].status = JobStatus::Downloading;
        stop.store(true, Ordering::Release);
        // El mismo que descargaba sigue: no se arranca otro.
        assert!(!request(
            &mut batch,
            DownloadOptions::default(),
            asked("b"),
            &stop
        ));
        complete(&mut batch.jobs[1]);
        assert!(finish(&mut batch, &stop, false));
        assert_eq!(next(&batch), Some(2));
    }

    #[test]
    fn an_aborted_song_can_be_asked_again() {
        let mut batch = Batch::default();
        add(&mut batch, asked("a").unwrap_or_default(), None, true);
        batch.jobs[0].status = JobStatus::Converting;
        abort(&mut batch, 1, "io");
        assert_eq!(batch.jobs[0].status, JobStatus::Failed);
        assert_eq!(batch.jobs[0].reason.as_deref(), Some("io"));
        add(&mut batch, asked("a").unwrap_or_default(), None, true);
        assert_eq!(batch.jobs[0].status, JobStatus::Pending);
    }
}
