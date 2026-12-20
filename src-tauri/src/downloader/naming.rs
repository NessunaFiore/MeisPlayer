//! Nombres de archivo seguros, como en v5.

use std::path::{Path, PathBuf};

const RESERVED: [&str; 22] = [
    "con", "prn", "aux", "nul", "com1", "com2", "com3", "com4", "com5", "com6", "com7", "com8",
    "com9", "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8", "lpt9",
];
const MAX_CHARS: usize = 120;

/// Solo letras, números, espacios y `-_,`.
pub fn safe(name: &str) -> String {
    let kept: String = name
        .chars()
        .filter(|c| c.is_alphanumeric() || " -_,".contains(*c))
        .take(MAX_CHARS)
        .collect();
    let kept = kept.trim();
    if kept.is_empty() || RESERVED.contains(&kept.to_lowercase().as_str()) {
        "audio".to_owned()
    } else {
        kept.to_owned()
    }
}

/// `Título.ext`, y `Título - Artista.ext` para cuando ya hay otra canción así.
pub fn candidates(folder: &Path, title: &str, artist: &str, extension: &str) -> [PathBuf; 2] {
    let title = safe(title);
    [
        folder.join(format!("{title}.{extension}")),
        folder.join(format!("{title} - {}.{extension}", safe(artist))),
    ]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn strips_path_characters_and_reserved_names() {
        assert_eq!(safe(r#"..\a/b:c*?"<>|"#), "abc");
        assert_eq!(safe("CON"), "audio");
        assert_eq!(safe("¿¡!?"), "audio");
        assert_eq!(safe("Canción, parte 2"), "Canción, parte 2");
    }
}
