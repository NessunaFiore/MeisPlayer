//! Lectura de SYLT y USLT en etiquetas ID3 2.3 y 2.4.

use super::decode::decode;
use super::embedded::Embedded;
use crate::model::LyricLine;

fn synchsafe(bytes: &[u8]) -> usize {
    bytes
        .iter()
        .fold(0, |total, &b| (total << 7) | usize::from(b & 0x7F))
}

/// Bytes de tramas que anuncia la cabecera.
pub fn tag_size(header: &[u8; 10]) -> Option<usize> {
    (&header[..3] == b"ID3" && matches!(header[3], 3 | 4)).then(|| synchsafe(&header[6..10]))
}

/// Separa un texto terminado en cero según su codificación.
fn split(data: &[u8], encoding: u8) -> (&[u8], &[u8]) {
    let wide = matches!(encoding, 1 | 2);
    let step = if wide { 2 } else { 1 };
    let end = (0..data.len().saturating_sub(step - 1))
        .step_by(step)
        .find(|&i| data[i..i + step].iter().all(|b| *b == 0));
    end.map_or((data, &[][..]), |i| (&data[..i], &data[i + step..]))
}

fn text(data: &[u8], encoding: u8) -> String {
    match encoding {
        0 => data.iter().map(|&b| char::from(b)).collect(),
        2 => decode(&[&[0xFE, 0xFF], data].concat()),
        _ => decode(data),
    }
}

/// `encoding, idioma, formato, contenido, descripción\0, (texto\0 marca)*`
fn synced(body: &[u8]) -> Option<Vec<LyricLine>> {
    let encoding = *body.first()?;
    // Solo marcas en milisegundos.
    if *body.get(4)? != 2 {
        return None;
    }
    let (_, mut rest) = split(body.get(6..)?, encoding);
    let mut lines = Vec::new();
    while !rest.is_empty() {
        let (words, tail) = split(rest, encoding);
        let at = tail.get(..4)?;
        lines.push(LyricLine {
            at_ms: Some(u32::from_be_bytes([at[0], at[1], at[2], at[3]])),
            text: text(words, encoding).trim().to_owned(),
        });
        rest = &tail[4..];
    }
    lines.sort_by_key(|l| l.at_ms);
    (!lines.is_empty()).then_some(lines)
}

fn unsynced(body: &[u8]) -> Option<String> {
    let encoding = *body.first()?;
    let (_, words) = split(body.get(4..)?, encoding);
    let words = text(words, encoding);
    let words = words.trim_end_matches('\0');
    (!words.trim().is_empty()).then(|| words.to_owned())
}

/// `tag` es la etiqueta completa, cabecera incluida. SYLT tiene preferencia.
pub fn lyrics(tag: &[u8]) -> Option<Embedded> {
    let version = *tag.get(3)?;
    let mut at = 10;
    let mut plain = None;
    while at + 10 <= tag.len() && tag[at] != 0 {
        let size = &tag[at + 4..at + 8];
        let size = if version == 4 {
            synchsafe(size)
        } else {
            u32::from_be_bytes([size[0], size[1], size[2], size[3]]) as usize
        };
        let body = tag.get(at + 10..(at + 10).saturating_add(size))?;
        match &tag[at..at + 4] {
            b"SYLT" => {
                if let Some(lines) = synced(body) {
                    return Some(Embedded::Timed(lines));
                }
            }
            b"USLT" => plain = plain.or_else(|| unsynced(body)),
            _ => {}
        }
        at += 10 + size;
    }
    plain.map(Embedded::Text)
}
