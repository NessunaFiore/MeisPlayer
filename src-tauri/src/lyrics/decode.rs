//! Lee archivos de letra en cualquier codificación habitual; nunca falla.

/// Caracteres de cp1252 entre 0x80 y 0x9F.
const CP1252: &str = "€\u{81}‚ƒ„…†‡ˆ‰Š‹Œ\u{8D}Ž\u{8F}\u{90}‘’“”•–—˜™š›œ\u{9D}žŸ";

fn utf16(data: &[u8], big: bool) -> String {
    let units = data.as_chunks::<2>().0.iter().map(|&pair| {
        if big {
            u16::from_be_bytes(pair)
        } else {
            u16::from_le_bytes(pair)
        }
    });
    char::decode_utf16(units)
        .map(|c| c.unwrap_or('\u{FFFD}'))
        .collect()
}

fn utf32(data: &[u8], big: bool) -> String {
    data.as_chunks::<4>()
        .0
        .iter()
        .map(|&bytes| {
            let code = if big {
                u32::from_be_bytes(bytes)
            } else {
                u32::from_le_bytes(bytes)
            };
            char::from_u32(code).unwrap_or('\u{FFFD}')
        })
        .collect()
}

pub fn decode(data: &[u8]) -> String {
    match data {
        [0xEF, 0xBB, 0xBF, rest @ ..] => return String::from_utf8_lossy(rest).into_owned(),
        [0xFF, 0xFE, 0, 0, rest @ ..] => return utf32(rest, false),
        [0, 0, 0xFE, 0xFF, rest @ ..] => return utf32(rest, true),
        [0xFF, 0xFE, rest @ ..] => return utf16(rest, false),
        [0xFE, 0xFF, rest @ ..] => return utf16(rest, true),
        _ => {}
    }
    // UTF-16 sin marca: muchos ceros en posiciones alternas.
    let head = &data[..data.len().min(200)];
    let zeros = |from: usize| {
        head.iter()
            .skip(from)
            .step_by(2)
            .filter(|b| **b == 0)
            .count()
    };
    if head.len() >= 4 && zeros(0) + zeros(1) >= head.len() / 4 {
        return utf16(data, zeros(0) > zeros(1));
    }
    if let Ok(text) = std::str::from_utf8(data) {
        return text.to_owned();
    }
    let high: Vec<char> = CP1252.chars().collect();
    data.iter()
        .map(|&b| match b {
            0x80..=0x9F => high[usize::from(b - 0x80)],
            _ => char::from(b),
        })
        .collect()
}
