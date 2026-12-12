import hashlib
import os
import struct
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from meisplayer.library import (  # noqa: E402
    LibraryStore,
    TrackInfo,
    filter_tracks,
    group_albums,
    group_artists,
    is_audio_file,
    read_track,
    scan_folder,
)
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
        from mutagen.id3 import APIC, TALB, TIT2, TPE1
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
        self.assertEqual(sha(p), before)

    def test_read_track_corrupt_never_raises(self):
        p = os.path.join(self.root, "bad.mp3")
        with open(p, "wb") as f:
            f.write(b"not audio at all")
        info = read_track(p, with_cover=True)
        self.assertEqual(info.title, "bad")

    def test_grouping_and_filter(self):
        tracks = [
            TrackInfo(path="1.mp3", title="Song A", artist="Artist 1", album="Album X", track_no=2),
            TrackInfo(path="2.mp3", title="Song B", artist="Artist 1", album="Album X", track_no=1),
            TrackInfo(path="3.mp3", title="Other", artist="Artist 2", album="Album Y", track_no=1),
        ]
        albums = group_albums(tracks)
        self.assertEqual(len(albums), 2)
        self.assertEqual([t.title for t in albums[0].tracks], ["Song B", "Song A"])
        artists = group_artists(tracks)
        self.assertEqual(len(artists), 2)
        self.assertEqual(artists[0].track_count, 2)
        self.assertEqual(len(filter_tracks(tracks, "album y")), 1)

    def test_store_persistence(self):
        db = os.path.join(self.root, "lib.db")
        s1 = LibraryStore(db)
        s1.add_folder("C:/Music")
        s1.upsert_tracks([TrackInfo(path="C:/Music/a.mp3", title="A", artist="X", album="Y")], "C:/Music")
        pid = s1.create_playlist("Favs")
        s1.playlist_add(pid, ["C:/Music/a.mp3"])
        s1.set("shuffle", True)

        s2 = LibraryStore(db)
        self.assertEqual(len(s2.folders()), 1)
        self.assertEqual(len(s2.all_tracks()), 1)
        self.assertEqual(s2.playlists()[0][1], "Favs")
        self.assertEqual(len(s2.playlist_paths(pid)), 1)
        self.assertTrue(s2.get("shuffle"))


class QueueTests(unittest.TestCase):
    def test_navigation_and_repeat(self):
        q = PlayQueue()
        q.set_items(["a", "b", "c"])
        self.assertIsNone(q.current)
        self.assertEqual(q.jump(1), "b")
        self.assertEqual(q.next(), "c")
        self.assertIsNone(q.next())
        q.set_repeat_mode("all")
        self.assertEqual(q.next(), "a")
        self.assertEqual(q.previous(), "c")
        q.set_repeat_mode("one")
        self.assertEqual(q.next(auto=True), "c")
        self.assertEqual(q.next(auto=False), "a")

    def test_shuffle_visits_all_and_upcoming_matches_order(self):
        q = PlayQueue()
        items = ["a", "b", "c", "d"]
        q.set_items(items, start=0)
        q.set_shuffle(True)
        upcoming = q.upcoming()
        self.assertEqual(len(upcoming), 4)
        self.assertEqual(upcoming[0], "a")
        seen = [q.current]
        for _ in range(3):
            seen.append(q.next())
        self.assertEqual(seen, upcoming)
        self.assertEqual(sorted(seen), sorted(items))
        self.assertIsNone(q.next())

    def test_empty(self):
        q = PlayQueue()
        self.assertIsNone(q.next())
        self.assertIsNone(q.previous())


if __name__ == "__main__":
    unittest.main()
