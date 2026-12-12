"""Smoke test headless del reproductor, mini-player, letras e integración (QT_QPA_PLATFORM=offscreen)."""
import os
import struct
import sys
import tempfile
import unittest
import wave

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QMainWindow,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

app = QApplication.instance() or QApplication([])


def wait(ms, cond=lambda: False):
    loop = QEventLoop()
    t = QTimer()
    t.setInterval(25)
    t.timeout.connect(lambda: loop.quit() if cond() else None)
    t.start()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()
    t.stop()


def make_wav(path, seconds=2.0, rate=8000):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack("<h", 0) * int(rate * seconds))


class PlayerSmoke(unittest.TestCase):
    def test_page_scan_persistence_lyrics_and_mini(self):
        from meisplayer.library import LibraryStore
        from meisplayer.library.covers import dominant_color_from_image
        from meisplayer.ui.player_page import PlayerPage

        with tempfile.TemporaryDirectory() as d:
            os.environ["MEIS_DATA_DIR"] = os.path.join(d, "appdata")
            music = os.path.join(d, "music")
            os.makedirs(music)
            make_wav(os.path.join(music, "a.wav"))
            make_wav(os.path.join(music, "b.wav"))
            with open(os.path.join(music, "a.lrc"), "w", encoding="utf-8") as f:
                f.write("[00:00.20]Primera linea\n[00:01.00]Segunda linea\n")

            store = LibraryStore(os.path.join(d, "lib.db"))
            page = PlayerPage(store=store)
            store.add_folder(music)
            page._start_scan(music)
            wait(5000, lambda: page.songs_model.rowCount() == 2)
            self.assertEqual(page.songs_model.rowCount(), 2)

            page._play_from_model(page.songs_model, 0)
            wait(5000, lambda: page.engine.duration_ms() > 0)
            self.assertGreater(page.engine.duration_ms(), 1000)

            # Letras sincronizadas descubiertas automáticamente
            self.assertTrue(page.lyrics_view._doc.is_synced)
            page.lyrics_view.update_position(500)
            self.assertEqual(page.lyrics_view._active_row, 0)
            page.lyrics_view.update_position(1200)
            self.assertEqual(page.lyrics_view._active_row, 1)

            # Mini-player sincroniza estado y modo letra flotante
            page.toggle_mini_player()
            self.assertIsNotNone(page._mini)
            self.assertTrue(page._mini.isVisible())
            page._mini.setGeometry(120, 140, 380, 210)
            page._save_mini_geometry(120, 140, 380, 210)
            self.assertTrue(page._mini.btn_lyrics.isEnabled())
            page._mini._toggle_lyrics_mode()
            self.assertEqual(page._mini._stack.currentIndex(), 1)
            page._mini.update_lyrics(500)
            self.assertEqual(page._mini.lbl_lyr_cur.text(), "Primera linea")
            page._mini.set_lyrics_doc(None)
            self.assertFalse(page._mini.btn_lyrics.isEnabled())
            self.assertEqual(page._mini._stack.currentIndex(), 0)
            page.toggle_shuffle()
            self.assertTrue(page.queue.shuffle)
            self.assertTrue(page._mini._shuffle)

            # MarqueeLabel no expande layout y resetea al salir
            page.lbl_title.setText("Un titulo extremadamente largo para probar el marquee sin aplastar")
            page.lbl_title.resize(80, 20)
            self.assertTrue(page.lbl_title._needs_scroll())
            page.lbl_title._tick()
            page.lbl_title.leaveEvent(None)
            self.assertEqual(page.lbl_title._offset, 0)

            # Color dominante
            img = QImage(16, 16, QImage.Format.Format_RGB32)
            img.fill(QColor(20, 120, 40))
            dom = dominant_color_from_image(img)
            self.assertGreater(dom.green(), dom.red())

            page.shutdown()
            wait(300)

            # Segunda instancia carga de memoria, restaura última reproducción y geometría mini
            page2 = PlayerPage(store=LibraryStore(os.path.join(d, "lib.db")))
            self.assertEqual(page2.songs_model.rowCount(), 2)
            self.assertTrue(page2.queue.shuffle)
            self.assertIsNotNone(page2.queue.current)
            self.assertEqual(os.path.basename(page2.queue.current.path), "a.wav")
            page2.toggle_mini_player()
            self.assertEqual(page2._mini.width(), 380)
            self.assertEqual(page2._mini.height(), 210)
            page2.shutdown()
            wait(200)

    def test_integration_inserts_player_second_above_history(self):
        from meisplayer.integration import integrar_reproductor

        with tempfile.TemporaryDirectory() as d:
            os.environ["MEIS_DATA_DIR"] = d
            win = QMainWindow()
            central = QWidget()
            lay = QHBoxLayout(central)
            sidebar = QFrame()
            sidebar.setObjectName("sidebar")
            sl = QVBoxLayout(sidebar)
            win.page_stack = QStackedWidget()
            win.nav_group = QButtonGroup(win)
            win.nav_buttons = []
            for idx in range(2):  # 0: Inicio, 1: Historial
                win.page_stack.addWidget(QWidget())
                b = QToolButton()
                b.setCheckable(True)
                sl.addWidget(b)
                win.nav_group.addButton(b, idx)
                win.nav_buttons.append(b)
            sl.addStretch(1)
            lay.addWidget(sidebar)
            lay.addWidget(win.page_stack)
            win.setCentralWidget(central)
            win._select_page = lambda i: (win.page_stack.setCurrentIndex(i), win.nav_buttons[i].setChecked(True))

            page = integrar_reproductor(win)
            self.assertIsNotNone(page)
            self.assertEqual(win.page_stack.count(), 3)
            self.assertIs(win.page_stack.widget(1), page)  # 2ª posición, encima de Historial
            win.nav_buttons[1].click()
            self.assertEqual(win.page_stack.currentIndex(), 1)
            win.nav_buttons[2].click()
            self.assertEqual(win.page_stack.currentIndex(), 2)
            page.shutdown()
            if getattr(win, "_windows_media_bridge", None):
                win._windows_media_bridge.shutdown()

    def test_integration_skips_when_no_sidebar(self):
        from meisplayer.integration import integrar_reproductor

        self.assertIsNone(integrar_reproductor(QMainWindow()))


if __name__ == "__main__":
    unittest.main()
