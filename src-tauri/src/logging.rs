//! Registro rotativo por tamaño (5 archivos de 2 MB) con redacción de datos sensibles.

use std::fs::{self, File, OpenOptions};
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::sync::Mutex;

const MAX_BYTES: u64 = 2 * 1024 * 1024;
const FILES: usize = 5;
const SENSITIVE: [&str; 5] = ["cookie", "authorization", "sapisid", "psid", "token"];

struct Rotating {
    dir: PathBuf,
    file: File,
    written: u64,
}

impl Rotating {
    fn open(dir: &Path) -> io::Result<Self> {
        fs::create_dir_all(dir)?;
        let file = OpenOptions::new()
            .create(true)
            .append(true)
            .open(log_path(dir, 0))?;
        let written = file.metadata()?.len();
        Ok(Self {
            dir: dir.to_path_buf(),
            file,
            written,
        })
    }

    fn rotate(&mut self) -> io::Result<()> {
        for index in (0..FILES - 1).rev() {
            let from = log_path(&self.dir, index);
            if from.exists() {
                fs::rename(from, log_path(&self.dir, index + 1))?;
            }
        }
        *self = Self::open(&self.dir)?;
        Ok(())
    }
}

impl Write for Rotating {
    fn write(&mut self, buffer: &[u8]) -> io::Result<usize> {
        let line = redact(&String::from_utf8_lossy(buffer));
        if self.written + line.len() as u64 > MAX_BYTES {
            self.rotate()?;
        }
        self.file.write_all(line.as_bytes())?;
        self.written += line.len() as u64;
        Ok(buffer.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        self.file.flush()
    }
}

fn log_path(dir: &Path, index: usize) -> PathBuf {
    dir.join(format!("meisplayer.{index}.log"))
}

/// Oculta la línea entera si menciona credenciales y recorta las consultas de las URL.
fn redact(text: &str) -> String {
    let lower = text.to_ascii_lowercase();
    if SENSITIVE.iter().any(|word| lower.contains(word)) {
        return "[línea redactada]\n".to_owned();
    }
    let words: Vec<String> = text
        .split(' ')
        .map(|word| match (word.contains("://"), word.split_once('?')) {
            (true, Some((base, _))) => {
                let end = if word.ends_with('\n') { "\n" } else { "" };
                format!("{base}?[redactado]{end}")
            }
            _ => word.to_owned(),
        })
        .collect();
    words.join(" ")
}

pub fn init(dir: &Path) -> io::Result<()> {
    let writer = Mutex::new(Rotating::open(dir)?);
    let subscriber = tracing_subscriber::fmt()
        .with_ansi(false)
        .with_writer(writer)
        .finish();
    tracing::subscriber::set_global_default(subscriber).map_err(io::Error::other)
}

#[cfg(test)]
mod tests {
    use super::redact;

    #[test]
    fn hides_credentials_and_url_queries() {
        assert_eq!(redact("Cookie: SID=abc\n"), "[línea redactada]\n");
        assert_eq!(
            redact("get https://x.test/v?sig=1\n"),
            "get https://x.test/v?[redactado]\n"
        );
        assert_eq!(redact("inicio correcto\n"), "inicio correcto\n");
    }
}
