"""Página 'Reproductor' (H1): biblioteca local + controles de reproducción."""

import threading
from typing import List

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSlider,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from meisplayer.library import AUDIO_EXTENSIONS, TrackInfo, is_audio_file, read_track, scan_folder
from meisplayer.player import PlayQueue
from meisplayer.player.engine import PlayerEngine
from meisplayer.ui.strings import t

_PATH_ROLE = Qt.ItemDataRole.UserRole
_COVER_SIZE = 64


def _fmt(ms: float) -> str:
    s = int(max(0, ms) // 1000)
    return f"{s // 60}:{s % 60:02d}"


class _ScanWorker(QObject):
    batch = Signal(list)
    finished = Signal()

    def __init__(self, paths_or_folder):
        super().__init__()
        self._src = paths_or_folder
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def run(self):
        batch: List[TrackInfo] = []
        try:
            if isinstance(self._src, str):
                paths = scan_folder(self._src, self._cancel.is_set)
            else:
                paths = iter(self._src)
            for p in paths:
                if self._cancel.is_set():
                    break
                batch.append(read_track(p))
                if len(batch) >= 25:
                    self.batch.emit(batch)
                    batch = []
            if batch and not self._cancel.is_set():
                self.batch.emit(batch)
        finally:
            self.finished.emit()


class PlayerPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.engine = PlayerEngine(self)
        self.queue: PlayQueue[TrackInfo] = PlayQueue()
        self._seeking = False
        self._workers: List[_ScanWorker] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(10)

        top = QHBoxLayout()
        self.btn_folder = QPushButton()
        self.btn_files = QPushButton()
        self.btn_clear = QPushButton()
        top.addWidget(self.btn_folder)
        top.addWidget(self.btn_files)
        top.addWidget(self.btn_clear)
        top.addStretch(1)
        self.status = QLabel()
        top.addWidget(self.status)
        root.addLayout(top)

        self.list = QListWidget()
        self.list.setUniformItemSizes(True)
        root.addWidget(self.list, 1)
        self.hint = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.hint.setWordWrap(True)
        root.addWidget(self.hint)

        bar = QHBoxLayout()
        self.cover = QLabel()
        self.cover.setFixedSize(_COVER_SIZE, _COVER_SIZE)
        self.cover.setScaledContents(True)
        bar.addWidget(self.cover)
        meta = QVBoxLayout()
        self.lbl_title = QLabel()
        self.lbl_artist = QLabel()
        meta.addWidget(self.lbl_title)
        meta.addWidget(self.lbl_artist)
        bar.addLayout(meta, 1)

        st = self.style()
        self.btn_prev = QPushButton(st.standardIcon(QStyle.StandardPixmap.SP_MediaSkipBackward), "")
        self.btn_play = QPushButton(st.standardIcon(QStyle.StandardPixmap.SP_MediaPlay), "")
        self.btn_next = QPushButton(st.standardIcon(QStyle.StandardPixmap.SP_MediaSkipForward), "")
        for b in (self.btn_prev, self.btn_play, self.btn_next):
            b.setFixedWidth(44)
            bar.addWidget(b)
        self.lbl_volume = QLabel()
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(int(self.engine.volume() * 100))
        self.volume.setFixedWidth(110)
        bar.addWidget(self.lbl_volume)
        bar.addWidget(self.volume)
        root.addLayout(bar)

        seek = QHBoxLayout()
        self.lbl_pos = QLabel("0:00")
        self.lbl_dur = QLabel("0:00")
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        seek.addWidget(self.lbl_pos)
        seek.addWidget(self.seek, 1)
        seek.addWidget(self.lbl_dur)
        root.addLayout(seek)

        # señales
        self.btn_folder.clicked.connect(self._pick_folder)
        self.btn_files.clicked.connect(self._pick_files)
        self.btn_clear.clicked.connect(self.clear)
        self.list.itemDoubleClicked.connect(lambda it: self._play_row(self.list.row(it)))
        self.btn_play.clicked.connect(self._toggle)
        self.btn_next.clicked.connect(self.next_track)
        self.btn_prev.clicked.connect(self.prev_track)
        self.volume.valueChanged.connect(lambda v: self.engine.set_volume(v / 100))
        self.seek.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.seek.sliderReleased.connect(self._seek_released)
        self.seek.sliderMoved.connect(lambda v: self.lbl_pos.setText(_fmt(v)))
        self.engine.position_changed.connect(self._on_position)
        self.engine.duration_changed.connect(self._on_duration)
        self.engine.playing_changed.connect(self._on_playing)
        self.engine.track_finished.connect(self.next_track)
        self.engine.error.connect(lambda m: self.status.setText(t("error", msg=m)))

        self.retranslate()

    # ---- textos ----
    def retranslate(self):
        self.btn_folder.setText(t("add_folder"))
        self.btn_files.setText(t("add_files"))
        self.btn_clear.setText(t("clear"))
        self.hint.setText(t("empty"))
        self.lbl_volume.setText(t("volume"))
        self.btn_prev.setToolTip(t("prev"))
        self.btn_next.setToolTip(t("next"))
        self.btn_play.setToolTip(t("play"))
        if self.queue.current is None:
            self.lbl_title.setText(t("nothing"))

    # ---- biblioteca ----
    def _pick_folder(self):
        folder = QFileDialog.getExistingDirectory(self, t("pick_folder"))
        if folder:
            self._start_scan(folder)

    def _pick_files(self):
        exts = " ".join("*" + e for e in AUDIO_EXTENSIONS)
        files, _ = QFileDialog.getOpenFileNames(self, t("pick_files"), "", f"Audio ({exts})")
        if files:
            self._start_scan(files)

    def _start_scan(self, src):
        worker = _ScanWorker(src)
        self._workers.append(worker)
        worker.batch.connect(self._add_tracks, Qt.ConnectionType.QueuedConnection)
        worker.finished.connect(lambda w=worker: self._scan_done(w), Qt.ConnectionType.QueuedConnection)
        self.status.setText(t("scanning", n=self.list.count()))
        threading.Thread(target=worker.run, daemon=True).start()

    def _add_tracks(self, tracks):
        for tr_ in tracks:
            self.queue.append(tr_)
            label = f"{tr_.artist} — {tr_.title}" if tr_.artist else tr_.title
            if tr_.duration_s:
                label += f"   [{_fmt(tr_.duration_s * 1000)}]"
            item = QListWidgetItem(label)
            item.setData(_PATH_ROLE, tr_.path)
            self.list.addItem(item)
        self.hint.setVisible(self.list.count() == 0)
        self.status.setText(t("scanning", n=self.list.count()))

    def _scan_done(self, worker):
        if worker in self._workers:
            self._workers.remove(worker)
        self.status.setText(t("done", n=self.list.count()))
        self.hint.setVisible(self.list.count() == 0)

    def add_paths(self, paths):
        files = [p for p in paths if is_audio_file(p)]
        if files:
            self._start_scan(files)

    def clear(self):
        self.engine.release()
        self.list.clear()
        self.queue.clear()
        self.hint.setVisible(True)
        self.lbl_title.setText(t("nothing"))
        self.lbl_artist.clear()
        self.cover.clear()
        self.status.clear()

    # ---- reproducción ----
    def _play_row(self, row: int):
        track = self.queue.jump(row)
        if track is None:
            return
        self.list.setCurrentRow(row)
        self.engine.load(track.path)
        info = read_track(track.path, with_cover=True)  # solo lectura
        self.lbl_title.setText(info.title)
        self.lbl_artist.setText(" · ".join(x for x in (info.artist, info.album) if x))
        pix = QPixmap()
        if info.cover and pix.loadFromData(info.cover):
            self.cover.setPixmap(pix)
        else:
            self.cover.clear()

    def _toggle(self):
        if self.queue.current is None and self.list.count():
            self._play_row(max(0, self.list.currentRow()))
        else:
            self.engine.toggle()

    def next_track(self):
        if self.queue.next() is not None:
            self._play_row(self.queue.index)
        else:
            self.engine.stop()

    def prev_track(self):
        if self.engine.position_ms() > 3000:
            self.engine.seek(0)
        elif self.queue.previous() is not None:
            self._play_row(self.queue.index)

    # ---- UI <- engine ----
    def _on_position(self, ms):
        if not self._seeking:
            self.seek.setValue(ms)
            self.lbl_pos.setText(_fmt(ms))

    def _on_duration(self, ms):
        self.seek.setRange(0, ms)
        self.lbl_dur.setText(_fmt(ms))

    def _on_playing(self, playing):
        icon = QStyle.StandardPixmap.SP_MediaPause if playing else QStyle.StandardPixmap.SP_MediaPlay
        self.btn_play.setIcon(self.style().standardIcon(icon))
        self.btn_play.setToolTip(t("pause") if playing else t("play"))

    def _seek_released(self):
        self._seeking = False
        self.engine.seek(self.seek.value())

    # ---- drag & drop ----
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        import os

        paths = []
        for url in e.mimeData().urls():
            p = url.toLocalFile()
            if os.path.isdir(p):
                self._start_scan(p)
            elif p:
                paths.append(p)
        self.add_paths(paths)

    def shutdown(self):
        for w in list(self._workers):
            w.cancel()
        self.engine.release()
