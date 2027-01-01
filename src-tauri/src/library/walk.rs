//! Compara una carpeta vigilada con lo que se sabía de ella.

use std::collections::{HashMap, HashSet};
use std::io::ErrorKind;
use std::path::{Path, PathBuf};
use std::time::UNIX_EPOCH;

use super::is_audio;

#[derive(Default)]
pub struct Walk {
    /// Archivos de audio, con su fecha.
    pub songs: Vec<(String, i64)>,
    /// Lo que Windows no dejó leer: puede que sus canciones sigan ahí.
    unread: Vec<PathBuf>,
}

pub fn walk(root: &Path) -> Walk {
    let mut walk = Walk::default();
    let mut pending = vec![root.to_path_buf()];
    while let Some(dir) = pending.pop() {
        if let Err(error) = visit(&dir, &mut walk, &mut pending) {
            // Si desapareció por el camino, sus canciones también.
            if error.kind() != ErrorKind::NotFound {
                walk.unread.push(dir);
            }
        }
    }
    walk
}

fn visit(dir: &Path, walk: &mut Walk, pending: &mut Vec<PathBuf>) -> std::io::Result<()> {
    for entry in std::fs::read_dir(dir)? {
        let entry = entry?;
        let path = entry.path();
        // `file_type` no sigue enlaces: así no hay ciclos.
        let Ok(kind) = entry.file_type() else {
            walk.unread.push(path);
            continue;
        };
        if kind.is_dir() {
            pending.push(path);
        } else if kind.is_file() && is_audio(&path) {
            let modified = seconds(entry.metadata().and_then(|m| m.modified()));
            walk.songs
                .push((path.to_string_lossy().into_owned(), modified));
        }
    }
    Ok(())
}

pub fn seconds(modified: std::io::Result<std::time::SystemTime>) -> i64 {
    modified
        .ok()
        .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
        .map_or(0, |d| d.as_secs() as i64)
}

/// Windows no distingue mayúsculas en las rutas.
pub fn lower(path: &Path) -> PathBuf {
    PathBuf::from(path.to_string_lossy().to_lowercase())
}

impl Walk {
    /// Las canciones de `folder` que ya no están, sin contar las de sitios que no se pudieron leer.
    pub fn gone(&self, folder: &str, known: &HashMap<String, (String, i64)>) -> Vec<String> {
        let seen: HashSet<&str> = self.songs.iter().map(|(path, _)| path.as_str()).collect();
        let unread: Vec<PathBuf> = self.unread.iter().map(|p| lower(p)).collect();
        let doubtful = |path: &str| {
            let path = lower(Path::new(path));
            unread.iter().any(|dir| path.starts_with(dir))
        };
        known
            .iter()
            .filter(|(path, (owner, _))| owner == folder && !seen.contains(path.as_str()))
            .filter(|(path, _)| !doubtful(path))
            .map(|(path, _)| path.clone())
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn songs_in_a_folder_that_cannot_be_read_stay() {
        let known = [r"C:\M\Rock\1.mp3", r"C:\M\Rock 2\2.mp3", r"C:\M\3.mp3"]
            .map(|path| (path.to_owned(), (r"C:\M".to_owned(), 0)))
            .into();
        let walk = Walk {
            songs: vec![(r"C:\M\3.mp3".to_owned(), 0)],
            unread: vec![PathBuf::from(r"C:\M\ROCK")],
        };
        assert_eq!(walk.gone(r"C:\M", &known), [r"C:\M\Rock 2\2.mp3"]);
        assert!(walk.gone(r"D:\Otra", &known).is_empty());
    }

    #[test]
    fn tells_a_missing_folder_from_an_unreadable_one() {
        let missing = std::env::temp_dir().join(format!("meis-walk-{}", std::process::id()));
        assert!(walk(&missing).unread.is_empty());
        // Un archivo no se puede abrir como carpeta.
        std::fs::write(&missing, b"x").expect("archivo");
        let blocked = walk(&missing);
        std::fs::remove_file(&missing).expect("limpiar");
        assert_eq!(blocked.unread, [missing]);
    }
}
