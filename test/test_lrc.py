import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from meisplayer.lyrics import (  # noqa: E402
    decode_lrc_bytes,
    find_active_index,
    parse_lrc,
    parse_lrc_bytes,
    set_offset_tag,
)

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "lrc")


def load(name):
    with open(os.path.join(FIX, name), "rb") as f:
        return parse_lrc_bytes(f.read())


class LrcParserTests(unittest.TestCase):
    def test_fraction_digits(self):
        d = load("decimals.lrc")
        self.assertEqual([l.time_ms for l in d.lines], [1500, 2500, 3500, 4000])

    def test_multiple_tags_per_line(self):
        d = load("multi_tags.lrc")
        self.assertEqual([(l.time_ms, l.text) for l in d.lines],
                         [(12000, "estribillo"), (20000, "verso"), (90500, "estribillo")])

    def test_offset_positive_advances(self):
        d = load("offset_positive.lrc")
        self.assertEqual(d.offset_ms, 500)
        self.assertEqual(d.lines[0].time_ms, 9500)

    def test_offset_negative_delays(self):
        d = load("offset_negative.lrc")
        self.assertEqual(d.offset_ms, -500)
        self.assertEqual(d.lines[0].time_ms, 10500)

    def test_offset_clamped_to_zero(self):
        d = parse_lrc("[offset:+5000]\n[00:01.00]x")
        self.assertEqual(d.lines[0].time_ms, 0)

    def test_enhanced(self):
        d = load("enhanced.lrc")
        self.assertTrue(d.enhanced)
        self.assertEqual(d.lines[0].text, "Hola mundo")
        self.assertEqual([(w.time_ms, w.text.strip()) for w in d.lines[0].words],
                         [(10000, "Hola"), (10500, "mundo")])
        self.assertEqual(d.lines[1].words, ())  # degrada a línea

    def test_bom_utf8(self):
        self.assertEqual(load("bom_utf8.lrc").lines[0].text, "canción ñandú")

    def test_crlf(self):
        d = load("crlf.lrc")
        self.assertEqual([l.text for l in d.lines], ["a", "b"])

    def test_unordered_sorted(self):
        d = load("unordered.lrc")
        self.assertEqual([l.text for l in d.lines], ["primera", "segunda", "tercera"])

    def test_corrupt_lines_ignored(self):
        d = load("corrupt.lrc")
        self.assertEqual([l.text for l in d.lines], ["buena", "otra buena"])
        self.assertEqual(d.unsynced, ["<<<>>>"])

    def test_empty_file(self):
        d = load("empty.lrc")
        self.assertEqual((d.lines, d.unsynced, d.metadata), ([], [], {}))
        self.assertFalse(d.is_synced)

    def test_metadata_only(self):
        d = load("metadata_only.lrc")
        self.assertEqual(d.lines, [])
        self.assertEqual(d.metadata["ar"], "Artista")
        self.assertEqual(d.metadata["length"], "03:45")
        self.assertEqual(set(d.metadata), {"ar", "ti", "al", "au", "by", "length", "re", "ve"})

    def test_instrumental_and_unsynced(self):
        d = load("instrumental.lrc")
        self.assertEqual([(l.time_ms, l.text) for l in d.lines],
                         [(5000, "hola"), (10000, ""), (15000, "adios")])
        self.assertEqual(d.unsynced, ["sin marca"])

    def test_encodings(self):
        for name, expected in (("utf16_le_bom.lrc", "café"),
                               ("utf16_le_nobom.lrc", "café"),
                               ("cp1252.lrc", "mañana café")):
            self.assertEqual(load(name).lines[0].text, expected, name)

    def test_never_raises(self):
        for junk in (None, 123, b"\x00\xff\xfe\x00", "[", "[[[]]]", "<<", "[00:00.00", "\x00" * 50):
            try:
                parse_lrc(junk if isinstance(junk, str) else "")
                parse_lrc_bytes(junk if isinstance(junk, bytes) else b"")
                decode_lrc_bytes(junk if isinstance(junk, bytes) else b"")
            except Exception as exc:  # pragma: no cover
                self.fail(f"lanzó {exc!r} con {junk!r}")
        self.assertFalse(parse_lrc(None).is_synced)

    def test_deterministic(self):
        a, b = load("multi_tags.lrc"), load("multi_tags.lrc")
        self.assertEqual(a, b)

    def test_find_active_index(self):
        times = [1000, 2000, 2000, 5000]
        self.assertEqual(find_active_index(times, 0), -1)
        self.assertEqual(find_active_index(times, 1000), 0)
        self.assertEqual(find_active_index(times, 1999), 0)
        self.assertEqual(find_active_index(times, 2000), 2)
        self.assertEqual(find_active_index(times, 99999), 3)
        self.assertEqual(find_active_index([], 5), -1)

    def test_set_offset_tag(self):
        src = "[ar:X]\n[offset:+100]\n[00:01.00]a\n"
        out = set_offset_tag(src, -250)
        self.assertEqual(out.count("[offset:"), 1)
        self.assertIn("[offset:-250]", out)
        self.assertEqual(parse_lrc(out).offset_ms, -250)
        self.assertNotIn("offset", set_offset_tag(out, 0))


if __name__ == "__main__":
    unittest.main()
