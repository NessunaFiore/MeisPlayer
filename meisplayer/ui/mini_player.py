"""Ventana flotante redimensionable del reproductor (Mini-Player)."""

from typing import Optional

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from meisplayer.library.covers import dominant_color_from_bytes
from meisplayer.ui.icons import make_player_icon, theme_color
from meisplayer.ui.strings import t

_EDGE = 7

_SLIDER_CSS = (
    "QSlider{background:transparent;border:none;}"
    "QSlider::groove:horizontal{height:3px;background:rgba(255,255,255,0.24);border-radius:1px;}"
    "QSlider::sub-page:horizontal{height:3px;background:#ffffff;border-radius:1px;}"
    "QSlider::handle:horizontal{width:10px;height:10px;margin:-4px 0;border-radius:5px;background:#ffffff;border:none;}"
)


def _fmt(ms: int) -> str:
    s = int(max(0, ms) // 1000)
    return f"{s // 60}:{s % 60:02d}"


class MiniPlayerWindow(QWidget):
    play_pause_clicked = Signal()
    prev_clicked = Signal()
    next_clicked = Signal()
    shuffle_clicked = Signal()
    repeat_clicked = Signal()
    seek_requested = Signal(int)
    volume_changed = Signal(int)
    restore_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumSize(280, 165)
        self.resize(350, 195)
        self.setMouseTracking(True)

        self._bg_color = QColor(34, 24, 46)
        self._seeking = False
        self._playing = False
        self._shuffle = False
        self._repeat_mode = "off"

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(6)

        # Barra superior: handle de arrastre + restaurar + cerrar
        top = QHBoxLayout()
        top.setSpacing(4)
        self.btn_restore = QPushButton()
        self.btn_restore.setIcon(make_player_icon("fullscreen", "#ffffff", 16))
        self.btn_restore.setFixedSize(24, 24)
        self.btn_restore.setStyleSheet("QPushButton{background:transparent;border:none;border-radius:12px;}QPushButton:hover{background:rgba(255,255,255,0.14);}")
        self.btn_close = QPushButton()
        self.btn_close.setIcon(make_player_icon("close", "#ffffff", 15))
        self.btn_close.setFixedSize(24, 24)
        self.btn_close.setStyleSheet("QPushButton{background:transparent;border:none;border-radius:12px;}QPushButton:hover{background:rgba(255,255,255,0.18);}")

        grip_hint = QLabel("⋮⋮")
        grip_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grip_hint.setStyleSheet("color: rgba(255,255,255,0.45); font-size: 11px; background: transparent;")
        top.addSpacing(24)
        top.addStretch(1)
        top.addWidget(grip_hint)
        top.addStretch(1)
        top.addWidget(self.btn_restore)
        top.addWidget(self.btn_close)
        root.addLayout(top)

        # Portada + Título/Artista
        mid = QHBoxLayout()
        mid.setSpacing(10)
        self.cover = QLabel()
        self.cover.setFixedSize(52, 52)
        self.cover.setStyleSheet("background: transparent;")
        mid.addWidget(self.cover)

        meta = QVBoxLayout()
        meta.setSpacing(2)
        self.lbl_title = QLabel(t("nothing"))
        self.lbl_title.setStyleSheet("color: #ffffff; font-size: 14px; font-weight: bold; background: transparent;")
        self.lbl_artist = QLabel("")
        self.lbl_artist.setStyleSheet("color: rgba(255,255,255,0.75); font-size: 12px; background: transparent;")
        meta.addWidget(self.lbl_title)
        meta.addWidget(self.lbl_artist)
        mid.addLayout(meta, 1)
        root.addLayout(mid)

        # Barra de progreso con timer de tiempo
        seek_row = QHBoxLayout()
        seek_row.setSpacing(6)
        self.lbl_pos = QLabel("0:00")
        self.lbl_pos.setStyleSheet("color: rgba(255,255,255,0.78); font-size: 10px; background: transparent;")
        self.lbl_dur = QLabel("0:00")
        self.lbl_dur.setStyleSheet("color: rgba(255,255,255,0.78); font-size: 10px; background: transparent;")
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        self.seek.setFixedHeight(16)
        self.seek.setStyleSheet(_SLIDER_CSS)
        seek_row.addWidget(self.lbl_pos)
        seek_row.addWidget(self.seek, 1)
        seek_row.addWidget(self.lbl_dur)
        root.addLayout(seek_row)

        # Controles + volumen transparente
        ctrl = QHBoxLayout()
        ctrl.setSpacing(4)
        btn_css = "QPushButton{background:transparent;border:none;border-radius:15px;}QPushButton:hover{background:rgba(255,255,255,0.14);}"
        self.btn_shuffle = QPushButton()
        self.btn_prev = QPushButton()
        self.btn_play = QPushButton()
        self.btn_next = QPushButton()
        self.btn_repeat = QPushButton()
        for b in (self.btn_shuffle, self.btn_prev, self.btn_next, self.btn_repeat):
            b.setFixedSize(30, 30)
            b.setStyleSheet(btn_css)
        self.btn_play.setFixedSize(36, 36)
        self.btn_play.setStyleSheet(
            "QPushButton{background:#ffffff;border:none;border-radius:18px;}"
            "QPushButton:hover{background:#e8e8e8;}"
        )

        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setFixedWidth(58)
        self.volume.setFixedHeight(16)
        self.volume.setStyleSheet(_SLIDER_CSS)

        ctrl.addWidget(self.volume)
        ctrl.addStretch(1)
        ctrl.addWidget(self.btn_shuffle)
        ctrl.addWidget(self.btn_prev)
        ctrl.addWidget(self.btn_play)
        ctrl.addWidget(self.btn_next)
        ctrl.addWidget(self.btn_repeat)
        ctrl.addStretch(1)
        ctrl.addSpacing(12)
        root.addLayout(ctrl)

        self.btn_play.clicked.connect(self.play_pause_clicked)
        self.btn_prev.clicked.connect(self.prev_clicked)
        self.btn_next.clicked.connect(self.next_clicked)
        self.btn_shuffle.clicked.connect(self.shuffle_clicked)
        self.btn_repeat.clicked.connect(self.repeat_clicked)
        self.btn_restore.clicked.connect(self.restore_requested)
        self.btn_close.clicked.connect(self.restore_requested)
        self.volume.valueChanged.connect(self.volume_changed)
        self.seek.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.seek.sliderReleased.connect(self._on_seek_released)
        self.seek.sliderMoved.connect(lambda v: self.lbl_pos.setText(_fmt(v)))

        self._refresh_icons()

    def _on_seek_released(self):
        self._seeking = False
        self.seek_requested.emit(self.seek.value())

    def set_track(self, title: str, artist: str, cover_bytes: Optional[bytes]) -> None:
        self.lbl_title.setText(title or t("nothing"))
        self.lbl_artist.setText(artist)
        self._bg_color = dominant_color_from_bytes(cover_bytes)
        pix = QPixmap()
        if cover_bytes and pix.loadFromData(cover_bytes):
            scaled = pix.scaled(
                52, 52,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            out = QPixmap(52, 52)
            out.fill(Qt.GlobalColor.transparent)
            p = QPainter(out)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            path = QPainterPath()
            path.addRoundedRect(0, 0, 52, 52, 7, 7)
            p.setClipPath(path)
            p.drawPixmap(0, 0, scaled)
            p.end()
            self.cover.setPixmap(out)
        else:
            self.cover.clear()
        self.update()

    def set_state(self, playing: bool, shuffle: bool, repeat_mode: str, volume_pct: int) -> None:
        self._playing = playing
        self._shuffle = shuffle
        self._repeat_mode = repeat_mode
        self.volume.blockSignals(True)
        self.volume.setValue(volume_pct)
        self.volume.blockSignals(False)
        self._refresh_icons()

    def set_position(self, pos_ms: int, dur_ms: int) -> None:
        if self.seek.maximum() != dur_ms:
            self.seek.setRange(0, max(0, dur_ms))
            self.lbl_dur.setText(_fmt(dur_ms))
        if not self._seeking:
            self.seek.setValue(max(0, pos_ms))
            self.lbl_pos.setText(_fmt(pos_ms))

    def _refresh_icons(self) -> None:
        accent = theme_color("accent", "#e879b9")
        self.btn_play.setIcon(make_player_icon("pause" if self._playing else "play", "#141414", 18))
        self.btn_prev.setIcon(make_player_icon("prev", "#ffffff", 16))
        self.btn_next.setIcon(make_player_icon("next", "#ffffff", 16))
        self.btn_shuffle.setIcon(make_player_icon("shuffle", accent if self._shuffle else "#ffffff", 16))
        rep_icon = "repeat_one" if self._repeat_mode == "one" else "repeat"
        rep_col = accent if self._repeat_mode != "off" else "#ffffff"
        self.btn_repeat.setIcon(make_player_icon(rep_icon, rep_col, 16))

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(self.rect().adjusted(1, 1, -1, -1), 14, 14)
        bg = QColor(self._bg_color)
        bg.setAlpha(224)
        p.fillPath(path, bg)
        p.setPen(QColor(255, 255, 255, 42))
        p.drawPath(path)
        # Indicador sutil de redimensionado en esquina inferior derecha
        p.setPen(QPen(QColor(255, 255, 255, 90), 1.4))
        w, h = self.width(), self.height()
        p.drawLine(w - 13, h - 5, w - 5, h - 13)
        p.drawLine(w - 9, h - 5, w - 5, h - 9)

    def _edges_at(self, pos: QPoint):
        edges = Qt.Edge(0)
        if pos.x() <= _EDGE:
            edges |= Qt.Edge.LeftEdge
        elif pos.x() >= self.width() - _EDGE:
            edges |= Qt.Edge.RightEdge
        if pos.y() <= _EDGE:
            edges |= Qt.Edge.TopEdge
        elif pos.y() >= self.height() - _EDGE:
            edges |= Qt.Edge.BottomEdge
        return edges

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.windowHandle():
            edges = self._edges_at(event.position().toPoint())
            if edges:
                self.windowHandle().startSystemResize(edges)
            else:
                self.windowHandle().startSystemMove()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        edges = self._edges_at(event.position().toPoint())
        if edges in (Qt.Edge.LeftEdge | Qt.Edge.TopEdge, Qt.Edge.RightEdge | Qt.Edge.BottomEdge):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif edges in (Qt.Edge.RightEdge | Qt.Edge.TopEdge, Qt.Edge.LeftEdge | Qt.Edge.BottomEdge):
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        elif edges & (Qt.Edge.LeftEdge | Qt.Edge.RightEdge):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif edges & (Qt.Edge.TopEdge | Qt.Edge.BottomEdge):
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        super().mouseMoveEvent(event)
