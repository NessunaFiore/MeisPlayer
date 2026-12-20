//! Añade USLT y SYLT a la etiqueta ID3v2.3 que escribe FFmpeg.

use crate::lyrics::online::Found as Lyrics;

/// UTF-16 con marca de orden, sin terminador.
fn utf16(text: &str) -> Vec<u8> {
    let mut bytes = vec![0xFF, 0xFE];
    bytes.extend(text.encode_utf16().flat_map(u16::to_le_bytes));
    bytes
}

fn frame(id: &[u8; 4], body: &[u8]) -> Vec<u8> {
    let mut out = id.to_vec();
    out.extend(u32::try_from(body.len()).unwrap_or(0).to_be_bytes());
    out.extend([0, 0]);
    out.extend(body);
    out
}

fn lyric_frames(lyrics: &Lyrics) -> Vec<u8> {
    // Codificación 1, idioma indeterminado, descripción vacía, texto.
    let mut plain = vec![1];
    plain.extend(b"und");
    plain.extend(utf16(""));
    plain.extend([0, 0]);
    plain.extend(utf16(&lyrics.plain));
    let mut frames = frame(b"USLT", &plain);
    if !lyrics.timed.is_empty() {
        // Marcas en milisegundos (2), contenido: letra (1).
        let mut synced = vec![1];
        synced.extend(b"und");
        synced.extend([2, 1]);
        synced.extend(utf16(""));
        synced.extend([0, 0]);
        for line in &lyrics.timed {
            synced.extend(utf16(&line.text));
            synced.extend([0, 0]);
            synced.extend(line.at_ms.unwrap_or(0).to_be_bytes());
        }
        frames.extend(frame(b"SYLT", &synced));
    }
    frames
}

/// Las tramas existentes, sin el relleno ni la letra anterior.
fn kept(frames: &[u8]) -> Vec<u8> {
    let mut out = Vec::new();
    let mut at = 0;
    while at + 10 <= frames.len() && frames[at] != 0 {
        let size = [
            frames[at + 4],
            frames[at + 5],
            frames[at + 6],
            frames[at + 7],
        ];
        let next = at
            .saturating_add(10)
            .saturating_add(u32::from_be_bytes(size) as usize);
        if next > frames.len() {
            break;
        }
        if ![&b"USLT"[..], b"SYLT"].contains(&&frames[at..at + 4]) {
            out.extend(&frames[at..next]);
        }
        at = next;
    }
    out
}

fn synchsafe(value: usize) -> [u8; 4] {
    [21, 14, 7, 0].map(|shift| ((value >> shift) & 0x7F) as u8)
}

/// `None` si el archivo no empieza por una etiqueta 2.3 sin cabecera extendida.
pub fn add_lyrics(file: &[u8], lyrics: &Lyrics) -> Option<Vec<u8>> {
    if file.len() < 10 || &file[..3] != b"ID3" || file[3] != 3 || file[5] != 0 {
        return None;
    }
    let size = file[6..10]
        .iter()
        .fold(0usize, |total, &b| (total << 7) | usize::from(b & 0x7F));
    let old = file.get(10..10 + size)?;
    let mut frames = kept(old);
    frames.extend(lyric_frames(lyrics));
    let mut out = file[..6].to_vec();
    out.extend(synchsafe(frames.len()));
    out.extend(frames);
    out.extend(&file[10 + size..]);
    Some(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::model::LyricLine;

    #[test]
    fn keeps_old_frames_and_audio() {
        let mut file = b"ID3\x03\x00\x00".to_vec();
        let mut old = frame(b"TIT2", b"\x00Uno");
        old.extend([0; 20]);
        file.extend(synchsafe(old.len()));
        file.extend(&old);
        file.extend(b"AUDIO");
        let lyrics = Lyrics {
            timed: vec![LyricLine {
                at_ms: Some(1500),
                text: "Hola".to_owned(),
            }],
            plain: "Hola".to_owned(),
        };
        let out = add_lyrics(&file, &lyrics).expect("tag");
        assert!(out.ends_with(b"AUDIO"));
        for id in [b"TIT2", b"USLT", b"SYLT"] {
            assert!(out.windows(4).any(|w| w == id));
        }
        let again = add_lyrics(&out, &lyrics).expect("tag");
        assert_eq!(again, out);
        assert!(add_lyrics(b"sin etiqueta", &lyrics).is_none());
    }
}
