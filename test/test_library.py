import hashlib
import os
import struct
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from meisplayer.library import is_audio_file, read_track, scan_folder  # noqa: E402
from meisplayer.player import PlayQueue  # noqa: E402


def make_wav(path, seconds=1.0, rate=8000):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack("<h", 0) * int(rate * seconds))


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_is_audio_file(self):
        for n in ("a.mp3", "a.FLAC", "a.wav", "a.ogg", "a.m4a", "a.opus"):
            self.assertTrue(is_audio_file(n), n)
        for n in ("a.txt", "a.lrc", "a.jpg", "a"):
            self.assertFalse(is_audio_file(n), n)

    def test_scan_recursive_sorted_ignores_others(self):
        os.makedirs(os.path.join(self.root, "sub"))
        for rel in ("b.wav", "a.wav", os.path.join("sub", "c.wav")):
            make_wav(os.path.join(self.root, rel))
        open(os.path.join(self.root, "notes.txt"), "w").close()
        found = [os.path.relpath(p, self.root) for p in scan_folder(self.root)]
        self.assertEqual(found, ["a.wav", "b.wav", os.path.join("sub", "c.wav")])

    def test_scan_cancel_and_missing_folder(self):
        make_wav(os.path.join(self.root, "a.wav"))
        self.assertEqual(list(scan_folder(self.root, lambda: True)), [])
        self.assertEqual(list(scan_folder(os.path.join(self.root, "nope"))), [])

    def test_read_track_untagged_uses_filename_and_duration(self):
        p = os.path.join(self.root, "Mi Cancion.wav")
        make_wav(p, 2.0)
        info = read_track(p)
        self.assertEqual(info.title, "Mi Cancion")
        self.assertAlmostEqual(info.duration_s, 2.0, places=1)

    def test_read_track_tags_and_cover_without_modifying_file(self):
        from mutagen.id3 import APIC, TIT2, TPE1, TALB
        from mutagen.wave import WAVE

        p = os.path.join(self.root, "x.wav")
        make_wav(p)
        audio = WAVE(p)
        audio.add_tags()
        audio.tags.add(TIT2(encoding=3, text="Titulo"))
        audio.tags.add(TPE1(encoding=3, text="Artista"))
        audio.tags.add(TALB(encoding=3, text="Album"))
        audio.tags.add(APIC(encoding=3, mime="image/png", type=3, desc="c", data=b"\x89PNGfake"))
        audio.save()
        before = sha(p)
        info = read_track(p, with_cover=True)
        self.assertEqual((info.title, info.artist, info.album), ("Titulo", "Artista", "Album"))
        self.assertEqual(info.cover, b"\x89PNGfake")
        self.assertEqual(sha(p), before)  # solo lectura

    def test_read_track_corrupt_never_raises(self):
        p = os.path.join(self.root, "bad.mp3")
        with open(p, "wb") as f:
            f.write(b"not audio at all")
        info = read_track(p, with_cover=True)
        self.assertEqual(info.title, "bad")


class QueueTests(unittest.TestCase):
    def test_navigation(self):
        q = PlayQueue()
        q.set_items(["a", "b", "c"])
        self.assertIsNone(q.current)
        self.assertEqual(q.jump(1), "b")
        self.assertEqual(q.next(), "c")
        self.assertIsNone(q.next())
        self.assertEqual(q.current, "c")
        self.assertEqual(q.previous(), "b")
        q.jump(0)
        self.assertEqual(q.previous(), "a")
        self.assertIsNone(q.jump(9))

    def test_empty(self):
        q = PlayQueue()
        self.assertIsNone(q.next())
        self.assertIsNone(q.previous())


if __name__ == "__main__":
    unittest.main()
