//! Los mismos casos que probaba la versión 5.

use super::*;
use crate::lyrics::decode::decode;

fn load(bytes: &[u8]) -> Parsed {
    parse(&decode(bytes))
}

fn times(parsed: &Parsed) -> Vec<u32> {
    parsed.lines.iter().filter_map(|l| l.at_ms).collect()
}

fn texts(parsed: &Parsed) -> Vec<&str> {
    parsed.lines.iter().map(|l| l.text.as_str()).collect()
}

macro_rules! fixture {
    ($name:literal) => {
        load(include_bytes!(concat!("fixtures/", $name, ".lrc")))
    };
}

#[test]
fn reads_stamps_in_every_shape() {
    assert_eq!(times(&fixture!("decimals")), [1500, 2500, 3500, 4000]);
    let multi = fixture!("multi_tags");
    assert_eq!(times(&multi), [12_000, 20_000, 90_500]);
    assert_eq!(texts(&multi), ["estribillo", "verso", "estribillo"]);
    assert_eq!(
        texts(&fixture!("unordered")),
        ["primera", "segunda", "tercera"]
    );
}

#[test]
fn keeps_offset_apart() {
    assert_eq!(fixture!("offset_positive").offset_ms, 500);
    assert_eq!(fixture!("offset_negative").offset_ms, -500);
}

#[test]
fn tolerates_enhanced_broken_and_empty_files() {
    assert_eq!(fixture!("enhanced").lines[0].text, "Hola mundo");
    let corrupt = fixture!("corrupt");
    assert_eq!(texts(&corrupt), ["buena", "otra buena"]);
    assert_eq!(corrupt.plain, ["<<<>>>"]);
    assert_eq!(fixture!("empty"), Parsed::default());
    assert!(fixture!("metadata_only").lines.is_empty());
    let pauses = fixture!("instrumental");
    assert_eq!(texts(&pauses), ["hola", "", "adios"]);
    assert_eq!(pauses.plain, ["sin marca"]);
    for junk in ["[", "[[[]]]", "<<", "[00:00.00", "[9999999999:00]x"] {
        parse(junk);
    }
}

#[test]
fn reads_every_encoding() {
    assert_eq!(fixture!("bom_utf8").lines[0].text, "canción ñandú");
    assert_eq!(texts(&fixture!("crlf")), ["a", "b"]);
    assert_eq!(fixture!("utf16_le_bom").lines[0].text, "café");
    assert_eq!(fixture!("utf16_le_nobom").lines[0].text, "café");
    assert_eq!(fixture!("cp1252").lines[0].text, "mañana café");
}

#[test]
fn rewrites_the_offset_tag() {
    let out = with_offset("[ar:X]\n[offset:+100]\n[00:01.00]a\n", -250);
    assert_eq!(out.matches("[offset:").count(), 1);
    assert_eq!(parse(&out).offset_ms, -250);
    assert!(!with_offset(&out, 0).contains("offset"));
}
