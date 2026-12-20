//! Exporta listas a una carpeta: JSON, y una página con las portadas.

use std::path::Path;

use crate::error::AppResult;
use crate::model::{Track, TrackRef};

fn escape(text: &str) -> String {
    text.replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace('"', "&quot;")
}

fn file_name(name: &str) -> String {
    let clean: String = name
        .chars()
        .map(|c| {
            if r#"<>:"/\|?*"#.contains(c) || c.is_control() {
                '_'
            } else {
                c
            }
        })
        .collect();
    let clean = clean.trim().trim_end_matches('.');
    if clean.is_empty() {
        "playlist".to_owned()
    } else {
        clean.to_owned()
    }
}

/// Las portadas locales se copian junto a la página; las remotas se enlazan.
fn cover(track: &Track, covers_dir: &Path, target: &Path) -> AppResult<String> {
    if let (TrackRef::Local { .. }, Some(key)) = (&track.source, &track.cover_key) {
        let source = super::covers::file(covers_dir, key);
        if source.exists() {
            std::fs::create_dir_all(target.join("covers"))?;
            std::fs::copy(source, super::covers::file(&target.join("covers"), key))?;
            return Ok(format!("covers/{key}.jpg"));
        }
    }
    Ok(track.cover_url.clone().unwrap_or_default())
}

pub fn write(target: &Path, name: &str, tracks: &[Track], covers_dir: &Path) -> AppResult<()> {
    let mut rows = String::new();
    let mut exported = Vec::new();
    for track in tracks {
        let image = cover(track, covers_dir, target)?;
        rows.push_str(&format!(
            "<li><img src=\"{}\" alt=\"\" width=\"64\" height=\"64\"> <b>{}</b> {}</li>\n",
            escape(&image),
            escape(&track.title),
            escape(&track.artist_line())
        ));
        exported.push(serde_json::json!({
            "title": track.title, "artists": track.artists, "album": track.album,
            "durationMs": track.duration_ms, "cover": image,
        }));
    }
    let header = tracks
        .first()
        .map(|t| cover(t, covers_dir, target))
        .transpose()?
        .unwrap_or_default();
    let html = format!(
        "<!doctype html><meta charset=\"utf-8\"><title>{title}</title>\n\
         <h1><img src=\"{}\" alt=\"\" width=\"160\" height=\"160\"> {title}</h1>\n<ol>\n{rows}</ol>\n",
        escape(&header),
        title = escape(name)
    );
    let base = file_name(name);
    std::fs::write(target.join(format!("{base}.html")), html)?;
    let json = serde_json::json!({ "name": name, "tracks": exported });
    std::fs::write(
        target.join(format!("{base}.json")),
        serde_json::to_vec_pretty(&json)?,
    )?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn writes_both_files_with_escaped_text() {
        let dir = std::env::temp_dir().join(format!("meis-export-{}", std::process::id()));
        std::fs::create_dir_all(&dir).expect("dir");
        write(&dir, "A/B <x>", &[], &dir).expect("export");
        let html = std::fs::read_to_string(dir.join("A_B _x_.html")).expect("html");
        assert!(html.contains("A/B &lt;x&gt;"));
        assert!(dir.join("A_B _x_.json").exists());
        std::fs::remove_dir_all(dir).expect("clean");
    }
}
