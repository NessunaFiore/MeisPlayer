"""Smoke test headless del reproductor (QT_QPA_PLATFORM=offscreen)."""
import os
import struct
import sys
import tempfile
import unittest
import wave

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QButtonGroup, QFrame, QMainWindow, QStackedWidget, QVBoxLayout, QWidget, QHBoxLayout  # noqa: E402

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
    def test_page_scan_and_engine_loads_duration(self):
        from meisplayer.ui.player_page import PlayerPage

        with tempfile.TemporaryDirectory() as d:
            for n in ("a.wav", "b.wav"):
                make_wav(os.path.join(d, n))
            page = PlayerPage()
            page._start_scan(d)
            wait(5000, lambda: page.list.count() == 2)
            self.assertEqual(page.list.count(), 2)
            page._play_row(0)
            wait(5000, lambda: page.engine.duration_ms() > 0)
            self.assertGreater(page.engine.duration_ms(), 1000)
            page.engine.seek(500)
            wait(1000, lambda: page.engine.position_ms() >= 400)
            self.assertGreaterEqual(page.engine.position_ms(), 400)
            page.engine.set_volume(0.3)
            self.assertAlmostEqual(page.engine.volume(), 0.3, places=1)
            page.shutdown()
            wait(300)

    def test_integration_adds_page_and_nav_button(self):
        from meisplayer.integration import integrar_reproductor

        win = QMainWindow()
        central = QWidget()
        lay = QHBoxLayout(central)
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sl = QVBoxLayout(sidebar)
        sl.addStretch(1)
        win.page_stack = QStackedWidget()
        win.nav_group = QButtonGroup(win)
        win.nav_buttons = []
        lay.addWidget(sidebar)
        lay.addWidget(win.page_stack)
        win.setCentralWidget(central)
        win.page_stack.addWidget(QWidget())
        from PySide6.QtWidgets import QToolButton

        b = QToolButton()
        b.setCheckable(True)
        sl.insertWidget(0, b)
        win.nav_buttons.append(b)
        win._select_page = lambda i: win.page_stack.setCurrentIndex(i)
        page = integrar_reproductor(win)
        self.assertIsNotNone(page)
        self.assertEqual(win.page_stack.count(), 2)
        self.assertEqual(len(win.nav_buttons), 2)
        win.nav_buttons[1].click()
        self.assertEqual(win.page_stack.currentIndex(), 1)

    def test_integration_skips_when_no_sidebar(self):
        from meisplayer.integration import integrar_reproductor

        self.assertIsNone(integrar_reproductor(QMainWindow()))


if __name__ == "__main__":
    unittest.main()
