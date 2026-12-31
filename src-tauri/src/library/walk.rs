//! Qué archivos de audio hay en una carpeta vigilada y cuáles ya no están.

use std::collections::{HashMap, HashSet};
use std::io::ErrorKind;
use std::path::{Path, PathBuf};

use super::is_audio;

/// Archivos de audio bajo `root`, con su fecha, y las carpetas que no se pudieron leer.
pub fn walk(root: &Path) -> (Vec<(String, i64)>, Vec<PathBuf>) {
    let mut found = Vec::new();
    let mut pending = vec![root.to_path_buf()];
    let mut unreadable = Vec::new();
    while let Some(dir) = pending.pop() {
        let entries = match std::fs::read_dir(&dir) {
            Ok(entries) => entries,
            // Borrada mientras se recorría: sus canciones sí se han ido.
            Err(error) if error.kind() == ErrorKind::NotFound => continue,
            Err(_) => {
                unreadable.push(dir);
                continue;
            }
        };
        for entry in entries {
            let Ok(entry) = entry else {
                unreadable.push(dir.clone());
                continue;
            };
            let path = entry.path();
            // `file_type` no sigue enlaces: así no hay ciclos.
            match entry.file_type() {
                Ok(kind) if kind.is_dir() => pending.push(path),
                Ok(kind) if kind.is_file() && is_audio(&path) => {
                    let modified =
                        super::scanner::seconds(entry.metadata().and_then(|m| m.modified()));
                    found.push((path.to_string_lossy().into_owned(), modified));
                }
                Ok(_) => {}
                Err(_) => unreadable.push(path),
            }
        }
    }
    (found, unreadable)
}

/// Las conocidas de `folder` que ya no están. De lo que no se pudo leer no se sabe nada.
pub fn gone(
    known: &HashMap<String, (String, i64)>,
    folder: &str,
    found: &[(String, i64)],
    unreadable: &[PathBuf],
) -> Vec<String> {
    // Windows no distingue mayúsculas, y una descarga puede haberse anotado con otras.
    let lower = |p: &Path| PathBuf::from(p.to_string_lossy().to_lowercase());
    let unreadable: Vec<PathBuf> = unreadable.iter().map(|dir| lower(dir)).collect();
    let present: HashSet<&str> = found.iter().map(|(p, _)| p.as_str()).collect();
    known
        .iter()
        .filter(|(path, (owner, _))| owner == folder && !present.contains(path.as_str()))
        .filter(|(path, _)| {
            let path = lower(Path::new(path));
            !unreadable.iter().any(|dir| path.starts_with(dir))
        })
        .map(|(path, _)| path.clone())
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reports_what_it_cannot_read() {
        // Un archivo en lugar de una carpeta: no se puede listar.
        let file = std::env::temp_dir().join(format!("meis-walk-{}", std::process::id()));
        std::fs::write(&file, b"x").expect("archivo");
        let (found, unreadable) = walk(&file);
        std::fs::remove_file(&file).expect("limpiar");
        assert!(found.is_empty());
        assert_eq!(unreadable, [file]);
    }

    #[test]
    fn keeps_what_is_inside_an_unreadable_folder() {
        let known: HashMap<_, _> = [r"C:\M\A\1.mp3", r"C:\M\AB\2.mp3"]
            .iter()
            .map(|p| ((*p).to_owned(), (r"C:\M".to_owned(), 0)))
            .collect();
        let removed = gone(&known, r"C:\M", &[], &[PathBuf::from(r"C:\M\A")]);
        assert_eq!(removed, [r"C:\M\AB\2.mp3"]);
    }

    #[test]
    fn ignores_case_when_matching_an_unreadable_folder() {
        let known: HashMap<_, _> = [(r"C:\M\a\1.mp3".to_owned(), (r"C:\M".to_owned(), 0))].into();
        let removed = gone(&known, r"C:\M", &[], &[PathBuf::from(r"C:\M\A")]);
        assert!(removed.is_empty());
    }
}
