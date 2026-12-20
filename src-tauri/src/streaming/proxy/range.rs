//! Cabecera Range de un solo tramo.

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct ByteRange {
    pub start: u64,
    /// Incluido.
    pub end: u64,
}

impl ByteRange {
    pub fn len(&self) -> u64 {
        self.end + 1 - self.start
    }
}

/// Sin cabecera es el archivo entero; `None` si el tramo no se puede servir.
pub fn parse(header: Option<&str>, total: u64) -> Option<ByteRange> {
    let last = total.checked_sub(1)?;
    let whole = ByteRange {
        start: 0,
        end: last,
    };
    let Some(spec) = header.and_then(|h| h.strip_prefix("bytes=")) else {
        return Some(whole);
    };
    let (from, to) = spec.split_once('-')?;
    let range = if from.is_empty() {
        let suffix: u64 = to.parse().ok().filter(|n| *n > 0)?;
        ByteRange {
            start: total.saturating_sub(suffix),
            end: last,
        }
    } else {
        let start = from.parse().ok()?;
        let end = if to.is_empty() {
            last
        } else {
            to.parse::<u64>().ok()?.min(last)
        };
        ByteRange { start, end }
    };
    (range.start <= range.end).then_some(range)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_the_three_forms() {
        let r = |h| parse(Some(h), 100).map(|r| (r.start, r.end));
        assert_eq!(parse(None, 100).map(|r| r.len()), Some(100));
        assert_eq!(r("bytes=10-19"), Some((10, 19)));
        assert_eq!(r("bytes=90-"), Some((90, 99)));
        assert_eq!(r("bytes=-5"), Some((95, 99)));
        assert_eq!(r("bytes=50-500"), Some((50, 99)));
        assert_eq!(r("bytes=100-"), None);
        assert_eq!(r("bytes=x-"), None);
        assert_eq!(parse(None, 0), None);
    }
}
