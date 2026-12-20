//! LRC estándar y mejorado, con varias marcas por línea y `[offset:]`.

use crate::model::LyricLine;

#[derive(Debug, Default, PartialEq)]
pub struct Parsed {
    /// Con marca de tiempo, ordenadas.
    pub lines: Vec<LyricLine>,
    /// Sin marca.
    pub plain: Vec<String>,
    pub offset_ms: i32,
}

/// `mm:ss`, `mm:ss.x`, `mm:ss.xx` o `mm:ss.xxx` a milisegundos.
fn stamp(tag: &str) -> Option<u32> {
    let (minutes, rest) = tag.split_once(':')?;
    let (seconds, fraction) = rest.split_once(['.', ':']).unwrap_or((rest, "0"));
    let digits = |s: &str, max: usize| {
        !s.is_empty() && s.len() <= max && s.bytes().all(|b| b.is_ascii_digit())
    };
    if !digits(minutes, 3) || !digits(seconds, 2) || !digits(fraction, 3) {
        return None;
    }
    let millis: u32 = format!("{fraction:0<3}").parse().ok()?;
    Some(minutes.parse::<u32>().ok()? * 60_000 + seconds.parse::<u32>().ok()? * 1000 + millis)
}

/// `[clave:valor]` de una etiqueta de datos conocida.
fn meta(line: &str) -> Option<(String, &str)> {
    const KNOWN: [&str; 9] = ["ar", "ti", "al", "au", "by", "length", "re", "ve", "offset"];
    let (key, value) = line.strip_prefix('[')?.strip_suffix(']')?.split_once(':')?;
    let key = key.to_ascii_lowercase();
    KNOWN.contains(&key.as_str()).then_some((key, value.trim()))
}

/// Quita las marcas por palabra del formato mejorado.
fn without_words(body: &str) -> String {
    let mut out = String::new();
    let mut rest = body;
    while let Some(open) = rest.find('<') {
        let close = rest[open..].find('>').map(|c| open + c);
        match close.filter(|&c| stamp(&rest[open + 1..c]).is_some()) {
            Some(close) => {
                out.push_str(&rest[..open]);
                rest = &rest[close + 1..];
            }
            None => {
                out.push_str(&rest[..=open]);
                rest = &rest[open + 1..];
            }
        }
    }
    out.push_str(rest);
    out.split_whitespace().collect::<Vec<_>>().join(" ")
}

pub fn parse(text: &str) -> Parsed {
    let mut parsed = Parsed::default();
    let text = text.replace('\u{feff}', "").replace('\r', "\n");
    for raw in text.lines() {
        let mut rest = raw.trim();
        if rest.is_empty() {
            continue;
        }
        if let Some((key, value)) = meta(rest) {
            if key == "offset" {
                parsed.offset_ms = value.trim_start_matches('+').parse().unwrap_or(0);
            }
            continue;
        }
        let mut stamps = Vec::new();
        while let Some((tag, tail)) = rest.strip_prefix('[').and_then(|r| r.split_once(']')) {
            let Some(at) = stamp(tag) else { break };
            stamps.push(at);
            rest = tail.trim_start();
        }
        if stamps.is_empty() {
            // Una etiqueta desconocida o rota se ignora.
            if !rest.starts_with('[') {
                parsed.plain.push(rest.to_owned());
            }
            continue;
        }
        let clean = without_words(rest);
        parsed.lines.extend(stamps.into_iter().map(|at| LyricLine {
            at_ms: Some(at),
            text: clean.clone(),
        }));
    }
    parsed.lines.sort_by_key(|l| l.at_ms);
    parsed
}

pub fn to_lrc(lines: &[LyricLine]) -> String {
    lines
        .iter()
        .map(|line| match line.at_ms {
            Some(at) => {
                let (minutes, rest) = (at / 60_000, at % 60_000);
                let (seconds, hundredths) = (rest / 1000, rest % 1000 / 10);
                format!("[{minutes:02}:{seconds:02}.{hundredths:02}]{}\n", line.text)
            }
            None => format!("{}\n", line.text),
        })
        .collect()
}

/// El mismo texto con una única etiqueta `[offset:]`.
pub fn with_offset(text: &str, offset_ms: i32) -> String {
    let mut out = String::new();
    if offset_ms != 0 {
        out = format!("[offset:{offset_ms:+}]\n");
    }
    for line in text.trim_start_matches('\u{feff}').lines() {
        if !meta(line.trim()).is_some_and(|(key, _)| key == "offset") {
            out.push_str(line);
            out.push('\n');
        }
    }
    out
}

#[cfg(test)]
#[path = "lrc_tests.rs"]
mod tests;
