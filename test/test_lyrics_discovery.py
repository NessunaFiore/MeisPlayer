import os
import struct
import sys
import tempfile
import unittest
import wave
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])

from meisplayer.lyrics import (  # noqa: E402
    discover_local_lyrics,
    fetch_lrclib_lyrics,
    parse_lrc,
    save_lrc_offset,
)
from meisplayer.ui.lyrics_view import LyricsView, _ACTIVE_ROLE, _WORD_IDX_ROLE  # noqa: E402


def make_wav(path, seconds=1.0, rate=8000):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack("<h", 0) * int(rate * seconds))


class LyricsDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_priority_sidecar_over_embedded_over_folder_over_txt(self):
        from mutagen.id3 import USLT
        from mutagen.wave import WAVE

        extra = os.path.join(self.root, "extra_lyrics")
        os.makedirs(extra)
        audio_path = os.path.join(self.root, "song.wav")
        make_wav(audio_path)

        # 4. Solo .txt
        txt_path = os.path.join(self.root, "song.txt")
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write("plain txt")
        res = discover_local_lyrics(audio_path, "Art", "Tit", extra)
        self.assertEqual(res.source, "txt")

        # 3. Carpeta opcional (por Artista - Titulo) gana sobre .txt
        folder_lrc = os.path.join(extra, "Art - Tit.lrc")
        with open(folder_lrc, "w", encoding="utf-8") as f:
            f.write("[00:01.00]from folder")
        res = discover_local_lyrics(audio_path, "Art", "Tit", extra)
        self.assertEqual(res.source, "folder")

        # 2. Embebida gana sobre carpeta
        w = WAVE(audio_path)
        w.add_tags()
        w.tags.add(USLT(encoding=3, lang="eng", desc="", text="[00:02.00]embedded"))
        w.save()
        res = discover_local_lyrics(audio_path, "Art", "Tit", extra)
        self.assertEqual(res.source, "embedded")

        # 1. Sidecar .lrc gana sobre todo
        sidecar = os.path.join(self.root, "song.lrc")
        with open(sidecar, "w", encoding="utf-8") as f:
            f.write("[00:03.00]sidecar")
        res = discover_local_lyrics(audio_path, "Art", "Tit", extra)
        self.assertEqual(res.source, "sidecar")
        self.assertEqual(res.lrc_path, sidecar)

    def test_save_offset_creates_backup_and_preserves_it(self):
        lrc = os.path.join(self.root, "x.lrc")
        original = "[00:10.00]hola\n[00:20.00]mundo\n"
        with open(lrc, "w", encoding="utf-8") as f:
            f.write(original)

        bak = save_lrc_offset(lrc, 300)
        self.assertTrue(os.path.isfile(bak))
        with open(bak, "r", encoding="utf-8") as f:
            self.assertEqual(f.read(), original)
        with open(lrc, "r", encoding="utf-8") as f:
            doc = parse_lrc(f.read())
        self.assertEqual(doc.offset_ms, 300)

        # Segundo guardado no sobreescribe el .bak original
        save_lrc_offset(lrc, -200)
        with open(bak, "r", encoding="utf-8") as f:
            self.assertEqual(f.read(), original)

    def test_lrclib_fetch_and_local_cache(self):
        cache = os.path.join(self.root, "cache")
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"syncedLyrics": "[00:05.00]cached line\n"}

        with patch("requests.get", return_value=mock_resp) as mget:
            res1 = fetch_lrclib_lyrics("Artist", "Title", 120.0, cache_dir=cache)
            self.assertIsNotNone(res1)
            self.assertEqual(res1.source, "lrclib")
            self.assertEqual(mget.call_count, 1)

            # Segunda llamada viene de caché local (0 requests)
            res2 = fetch_lrclib_lyrics("Artist", "Title", 120.0, cache_dir=cache)
            self.assertIsNotNone(res2)
            self.assertEqual(res2.source, "cache")
            self.assertEqual(mget.call_count, 1)

    def test_lyrics_view_karaoke_word_highlight_and_live_offset(self):
        audio_path = os.path.join(self.root, "k.wav")
        make_wav(audio_path)
        lrc_path = os.path.join(self.root, "k.lrc")
        with open(lrc_path, "w", encoding="utf-8") as f:
            f.write("[00:10.00]<00:10.00>Hola <00:10.50>mundo\n[00:12.00]adios\n")

        view = LyricsView()
        view.set_track(audio_path, "K", "Art", None, 20.0)
        view.update_position(10_100)
        it = view.model.item(0)
        self.assertTrue(it.data(_ACTIVE_ROLE))
        self.assertEqual(it.data(_WORD_IDX_ROLE), 0)

        view.update_position(10_600)
        self.assertEqual(it.data(_WORD_IDX_ROLE), 1)

        # Ajuste en vivo +1000ms adelanta la línea de 12.0s a 11.0s
        view.adjust_offset(1000)
        view.update_position(11_100)
        self.assertEqual(view._active_row, 1)


if __name__ == "__main__":
    unittest.main()
