//! Cuándo empieza y cuándo termina una tanda de descargas.

use super::batch;
use crate::model::{Batch, DownloadOptions, JobStatus, Song};

/// Suma lo pedido. Con `stopping`, la tanda en marcha ya se iba a cerrar y pasa a ser esta.
pub fn open(batch: &mut Batch, options: DownloadOptions, songs: Option<Vec<Song>>, stopping: bool) {
    if !batch.running || stopping {
        batch.options = options;
        batch.running = true;
        batch.paused = false;
        batch.direct = songs.is_some();
    }
    if let Some(songs) = songs {
        batch::add(batch, songs, None, true);
    } else {
        batch.direct = false;
        batch::retry_failed(batch);
    }
}

/// Verdadero si hay que seguir, porque entretanto llegó otra canción. Si no, la tanda queda cerrada.
pub fn goes_on(batch: &mut Batch, halted: bool) -> bool {
    if !halted && batch::next(batch).is_some() {
        return true;
    }
    close(batch);
    false
}

pub fn close(batch: &mut Batch) {
    (batch.running, batch.paused, batch.direct) = (false, false, false);
}

/// Una canción a medias que ya nadie va a terminar: queda fallida y se puede pedir otra vez.
pub fn give_up(batch: &mut Batch, id: u32, reason: &str) {
    for job in batch.jobs.iter_mut().filter(|j| j.id == id) {
        if matches!(job.status, JobStatus::Downloading | JobStatus::Converting) {
            job.status = JobStatus::Failed;
            job.reason = Some(reason.to_owned());
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn song(link: &str) -> Option<Vec<Song>> {
        let link = link.to_owned();
        Some(vec![Song {
            link,
            ..Song::default()
        }])
    }

    fn downloading() -> Batch {
        let mut batch = Batch::default();
        open(&mut batch, DownloadOptions::default(), song("a"), false);
        batch.jobs[0].status = JobStatus::Downloading;
        batch
    }

    #[test]
    fn a_song_asked_while_stopping_still_downloads() {
        let mut batch = downloading();
        open(&mut batch, DownloadOptions::default(), song("b"), true);
        batch::complete(&mut batch.jobs[1]);
        assert!(goes_on(&mut batch, false));
        assert!(batch.running);
        assert_eq!(batch::next(&batch), Some(2));
    }

    #[test]
    fn stopping_leaves_the_rest_waiting() {
        let mut batch = downloading();
        open(&mut batch, DownloadOptions::default(), song("b"), false);
        assert!(!goes_on(&mut batch, true));
        assert!(!batch.running);
        assert_eq!(batch.jobs[0].status, JobStatus::Pending);
    }

    #[test]
    fn a_song_that_could_not_be_saved_can_be_asked_again() {
        let mut batch = downloading();
        give_up(&mut batch, 1, "io");
        assert_eq!(batch.jobs[0].status, JobStatus::Failed);
        open(&mut batch, DownloadOptions::default(), song("a"), false);
        assert_eq!(batch.jobs.len(), 1);
        assert_eq!(batch.jobs[0].status, JobStatus::Pending);
    }
}
