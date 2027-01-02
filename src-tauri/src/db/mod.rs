//! SQLite en un hilo dedicado: ninguna consulta bloquea la interfaz.

pub mod legacy;

use std::path::Path;
use std::sync::mpsc;

use rusqlite::Connection;
use tokio::sync::oneshot;

use crate::error::{AppError, AppResult};

type Job = Box<dyn FnOnce(&mut Connection) + Send>;

const MIGRATIONS: [&str; 8] = [
    include_str!("migrations/0001_init.sql"),
    include_str!("migrations/0002_playback.sql"),
    include_str!("migrations/0003_history_playlists.sql"),
    include_str!("migrations/0004_library.sql"),
    include_str!("migrations/0005_downloads.sql"),
    include_str!("migrations/0006_artist_photos.sql"),
    include_str!("migrations/0007_link_sync.sql"),
    include_str!("migrations/0008_sync.sql"),
];

#[derive(Clone)]
pub struct Db {
    jobs: mpsc::Sender<Job>,
}

impl Db {
    pub fn open(path: &Path) -> AppResult<Self> {
        let mut connection = Connection::open(path)?;
        connection.pragma_update(None, "journal_mode", "WAL")?;
        connection.pragma_update(None, "foreign_keys", true)?;
        migrate(&mut connection)?;
        let (jobs, queue) = mpsc::channel::<Job>();
        std::thread::Builder::new()
            .name("sqlite".to_owned())
            .spawn(move || {
                for job in queue {
                    job(&mut connection);
                }
            })?;
        Ok(Self { jobs })
    }

    pub async fn call<T, F>(&self, task: F) -> AppResult<T>
    where
        T: Send + 'static,
        F: FnOnce(&mut Connection) -> AppResult<T> + Send + 'static,
    {
        let (reply, result) = oneshot::channel();
        let job: Job = Box::new(move |connection| {
            // Si quien pidió el dato ya no espera, el resultado se descarta.
            let _ = reply.send(task(connection));
        });
        self.jobs
            .send(job)
            .map_err(|_| AppError::Internal("hilo de base de datos detenido".to_owned()))?;
        result
            .await
            .map_err(|_| AppError::Internal("consulta interrumpida".to_owned()))?
    }
}

pub fn migrate(connection: &mut Connection) -> AppResult<()> {
    let version: usize = connection.query_row("PRAGMA user_version", [], |row| row.get(0))?;
    for (index, sql) in MIGRATIONS.iter().enumerate().skip(version) {
        let transaction = connection.transaction()?;
        transaction.execute_batch(sql)?;
        transaction.pragma_update(None, "user_version", index + 1)?;
        transaction.commit()?;
    }
    Ok(())
}
