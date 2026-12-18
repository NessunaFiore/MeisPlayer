"""Ventana flotante redimensionable del reproductor (Mini-Player) con modo letra y menú contextual."""

from typing import Optional

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from meisplayer.library.covers import dominant_color_from_bytes
from meisplayer.lyrics import LrcDocument, find_active_index
from meisplayer.ui.widgets.safe_controls import SafeSlider as ClickableSlider
from meisplayer.ui.icons import make_player_icon, theme_color
from meisplayer.ui.marquee_label import MarqueeLabel
from meisplayer.ui.strings import t

_EDGE = 7


def _fmt(ms: int) -> str:
    s = int(max(0, ms) // 1000)
    return f"{s // 60}:{s % 60:02d}"


class MiniPlayerWindow(QWidget):
    play_pause_clicked = Signal()
    prev_clicked = Signal()
    next_clicked = Signal()
    shuffle_clicked = Signal()
    repeat_clicked = Signal()
    favorite_clicked = Signal()
    seek_requested = Signal(int)
    volume_changed = Signal(int)
    restore_requested = Signal()
    geometry_changed = Signal(int, int, int, int)
    context_menu_requested = Signal(object)  # QPoint global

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
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(
            lambda pos: self.context_menu_requested.emit(self.mapToGlobal(pos))
        )

        self._bg_color = QColor(34, 24, 46)
        self._seeking = False
        self._playing = False
        self._shuffle = False
        self._is_favorite = False
        self._repeat_mode = "off"
        self._lyrics_doc = LrcDocument()
        self._active_lyric_idx = -2

        slider_css = ClickableSlider.build_stylesheet(
            accent=theme_color("foreground", "#ffffff"),
            track="rgba(255,255,255,0.24)",
            handle=theme_color("foreground", "#ffffff"),
            groove_height=3,
            handle_size=10,
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 10)
        root.setSpacing(4)

        # Barra superior: letra + handle de arrastre + más opciones (...) + restaurar + cerrar
        top = QHBoxLayout()
        top.setSpacing(4)
        top_btn_css = (
            "QPushButton{background:transparent;border:none;border-radius:12px;color:#ffffff;}"
            "QPushButton:hover{background:rgba(255,255,255,0.14);}"
            "QPushButton:disabled{opacity:0.35;}"
        )
        self.btn_lyrics = QPushButton()
        self.btn_lyrics.setFixedSize(24, 24)
        self.btn_lyrics.setStyleSheet(top_btn_css)
        self.btn_lyrics.setEnabled(False)
        self.btn_lyrics.setToolTip(t("lyrics_btn"))

        self.btn_favorite = QPushButton()
        self.btn_favorite.setFixedSize(24, 24)
        self.btn_favorite.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_favorite.setStyleSheet(top_btn_css)
        self.btn_favorite.setToolTip("Añadir a Favoritos")

        self.btn_more = QPushButton()
        self.btn_more.setIcon(make_player_icon("more", "#ffffff", 15))
        self.btn_more.setFixedSize(24, 24)
        self.btn_more.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_more.setStyleSheet(top_btn_css)
        self.btn_more.setToolTip("Más opciones")

        self.btn_restore = QPushButton()
        self.btn_restore.setIcon(make_player_icon("fullscreen", "#ffffff", 16))
        self.btn_restore.setFixedSize(24, 24)
        self.btn_restore.setStyleSheet(top_btn_css)

        self.btn_close = QPushButton()
        self.btn_close.setIcon(make_player_icon("close", "#ffffff", 15))
        self.btn_close.setFixedSize(24, 24)
        self.btn_close.setStyleSheet(
            "QPushButton{background:transparent;border:none;border-radius:12px;}"
            "QPushButton:hover{background:rgba(255,255,255,0.18);}"
        )

        grip_hint = QLabel("⋮⋮")
        grip_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grip_hint.setStyleSheet("color: rgba(255,255,255,0.45); font-size: 11px; background: transparent;")
        top.addWidget(self.btn_lyrics)
        top.addWidget(self.btn_favorite)
        top.addStretch(1)
        top.addWidget(grip_hint)
        top.addStretch(1)
        top.addWidget(self.btn_more)
        top.addWidget(self.btn_restore)
        top.addWidget(self.btn_close)
        root.addLayout(top)

        self._stack = QStackedWidget()
        self._stack.setStyleSheet("background: transparent;")

        # --- Página 0: Controles del mini-player ---
        ctrl_page = QWidget()
        ctrl_page.setStyleSheet("background: transparent;")
        cpl = QVBoxLayout(ctrl_page)
        cpl.setContentsMargins(0, 0, 0, 0)
        cpl.setSpacing(6)

        mid = QHBoxLayout()
        mid.setSpacing(10)
        self.cover = QLabel()
        self.cover.setFixedSize(52, 52)
        self.cover.setStyleSheet("background: transparent;")
        mid.addWidget(self.cover)

        meta = QVBoxLayout()
        meta.setSpacing(2)
        self.lbl_title = MarqueeLabel(t("nothing"), "#ffffff")
        self.lbl_title.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.lbl_artist = MarqueeLabel("", "#d0d0d0")
        self.lbl_artist.setFont(QFont("Segoe UI", 9))
        meta.addWidget(self.lbl_title)
        meta.addWidget(self.lbl_artist)
        mid.addLayout(meta, 1)
        cpl.addLayout(mid)

        seek_row = QHBoxLayout()
        seek_row.setSpacing(6)
        self.lbl_pos = QLabel("0:00")
        self.lbl_pos.setStyleSheet("color: rgba(255,255,255,0.78); font-size: 10px; background: transparent;")
        self.lbl_dur = QLabel("0:00")
        self.lbl_dur.setStyleSheet("color: rgba(255,255,255,0.78); font-size: 10px; background: transparent;")
        self.seek = ClickableSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        self.seek.setFixedHeight(16)
        self.seek.setStyleSheet(slider_css)
        seek_row.addWidget(self.lbl_pos)
        seek_row.addWidget(self.seek, 1)
        seek_row.addWidget(self.lbl_dur)
        cpl.addLayout(seek_row)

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

        self.volume = ClickableSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setFixedWidth(58)
        self.volume.setFixedHeight(16)
        self.volume.setStyleSheet(slider_css)

        ctrl.addWidget(self.volume)
        ctrl.addStretch(1)
        ctrl.addWidget(self.btn_shuffle)
        ctrl.addWidget(self.btn_prev)
        ctrl.addWidget(self.btn_play)
        ctrl.addWidget(self.btn_next)
        ctrl.addWidget(self.btn_repeat)
        ctrl.addStretch(1)
        ctrl.addSpacing(12)
        cpl.addLayout(ctrl)
        self._stack.addWidget(ctrl_page)

        # --- Página 1: Solo letra flotante sincronizada (5 líneas) ---
        lyr_page = QWidget()
        lyr_page.setStyleSheet("background: transparent;")
        lpl = QVBoxLayout(lyr_page)
        lpl.setContentsMargins(6, 4, 6, 6)
        lpl.setSpacing(4)
        lpl.addStretch(1)
        self.lbl_lyr_prev2 = QLabel()
        self.lbl_lyr_prev = QLabel()
        self.lbl_lyr_cur = QLabel()
        self.lbl_lyr_next = QLabel()
        self.lbl_lyr_next2 = QLabel()
        for lbl, css in (
            (self.lbl_lyr_prev2, "color: rgba(255,255,255,0.28); font-size: 11px; background: transparent;"),
            (self.lbl_lyr_prev, "color: rgba(255,255,255,0.52); font-size: 12px; background: transparent;"),
            (self.lbl_lyr_cur, "color: #ffffff; font-size: 15px; font-weight: bold; background: transparent;"),
            (self.lbl_lyr_next, "color: rgba(255,255,255,0.52); font-size: 12px; background: transparent;"),
            (self.lbl_lyr_next2, "color: rgba(255,255,255,0.28); font-size: 11px; background: transparent;"),
        ):
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setWordWrap(True)
            lbl.setStyleSheet(css)
            lpl.addWidget(lbl)
        lpl.addStretch(1)
        self._stack.addWidget(lyr_page)

        root.addWidget(self._stack, 1)

        self.btn_lyrics.clicked.connect(self._toggle_lyrics_mode)
        self.btn_favorite.clicked.connect(self.favorite_clicked)
        self.btn_more.clicked.connect(
            lambda: self.context_menu_requested.emit(
                self.btn_more.mapToGlobal(self.btn_more.rect().bottomLeft())
            )
        )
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

    def _toggle_lyrics_mode(self):
        if not self._lyrics_doc.is_synced:
            return
        self._stack.setCurrentIndex(0 if self._stack.currentIndex() == 1 else 1)
        self._refresh_icons()

    def _on_seek_released(self):
        self._seeking = False
        pos = max(self.seek.minimum(), min(self.seek.maximum(), self.seek.value()))
        self.seek_requested.emit(pos)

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

    def set_lyrics_doc(self, doc: Optional[LrcDocument]) -> None:
        self._lyrics_doc = doc if (doc is not None and doc.is_synced) else LrcDocument()
        self._active_lyric_idx = -2
        synced = self._lyrics_doc.is_synced
        self.btn_lyrics.setEnabled(synced)
        if not synced and self._stack.currentIndex() == 1:
            self._stack.setCurrentIndex(0)
        self.lbl_lyr_prev2.clear()
        self.lbl_lyr_prev.clear()
        self.lbl_lyr_cur.setText("♪" if synced else "")
        self.lbl_lyr_next.clear()
        self.lbl_lyr_next2.clear()
        self._refresh_icons()

    def update_lyrics(self, pos_ms: int) -> None:
        if not self._lyrics_doc.is_synced:
            return
        idx = find_active_index(self._lyrics_doc.times, max(0, pos_ms))
        if idx == self._active_lyric_idx:
            return
        self._active_lyric_idx = idx
        lines = self._lyrics_doc.lines
        n = len(lines)
        self.lbl_lyr_prev2.setText(lines[idx - 2].text if 0 <= idx - 2 < n else "")
        self.lbl_lyr_prev.setText(lines[idx - 1].text if 0 <= idx - 1 < n else "")
        self.lbl_lyr_cur.setText((lines[idx].text or "♪") if 0 <= idx < n else "♪")
        self.lbl_lyr_next.setText(lines[idx + 1].text if 0 <= idx + 1 < n else "")
        self.lbl_lyr_next2.setText(lines[idx + 2].text if 0 <= idx + 2 < n else "")

    def set_favorite(self, is_favorite: bool) -> None:
        self._is_favorite = bool(is_favorite)
        self._refresh_icons()

    def set_state(self, playing: bool, shuffle: bool, repeat_mode: str, volume_pct: int) -> None:
        self._playing = playing
        self._shuffle = shuffle
        self._repeat_mode = repeat_mode
        if not self.volume.is_dragging:
            self.volume.blockSignals(True)
            self.volume.setValue(max(0, min(100, int(volume_pct))))
            self.volume.blockSignals(False)
        self._refresh_icons()

    def set_position(self, pos_ms: int, dur_ms: int) -> None:
        if self.seek.maximum() != dur_ms:
            self.seek.setRange(0, max(0, dur_ms))
            self.lbl_dur.setText(_fmt(dur_ms))
        if not self._seeking and not self.seek.is_dragging:
            self.seek.setValue(max(0, pos_ms))
            self.lbl_pos.setText(_fmt(pos_ms))

    def _refresh_icons(self) -> None:
        accent = theme_color("accent", "#e879b9")
        self.btn_play.setIcon(make_player_icon("pause" if self._playing else "play", "#141414", 18))
        self.btn_prev.setIcon(make_player_icon("prev", "#ffffff", 16))
        self.btn_next.setIcon(make_player_icon("next", "#ffffff", 16))
        self.btn_shuffle.setIcon(
            make_player_icon("shuffle", accent if self._shuffle else "#9a9a9a", 16, active=self._shuffle)
        )
        rep_icon = "repeat_one" if self._repeat_mode == "one" else "repeat"
        rep_on = self._repeat_mode != "off"
        self.btn_repeat.setIcon(
            make_player_icon(rep_icon, accent if rep_on else "#9a9a9a", 16, active=rep_on)
        )
        lyr_active = self._stack.currentIndex() == 1
        lyr_col = accent if lyr_active else ("#ffffff" if self._lyrics_doc.is_synced else "#666666")
        self.btn_lyrics.setIcon(make_player_icon("lyrics", lyr_col, 15, active=lyr_active))
        self.btn_favorite.setIcon(
            make_player_icon(
                "heart_filled" if self._is_favorite else "heart",
                accent if self._is_favorite else "#ffffff",
                15,
            )
        )
        self.btn_favorite.setToolTip(
            "Quitar de Favoritos" if self._is_favorite else "Añadir a Favoritos"
        )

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

    def _emit_geometry(self) -> None:
        g = self.geometry()
        self.geometry_changed.emit(g.x(), g.y(), g.width(), g.height())

    def moveEvent(self, event) -> None:
        super().moveEvent(event)
        if self.isVisible():
            self._emit_geometry()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.isVisible():
            self._emit_geometry()

    def hideEvent(self, event) -> None:
        self._emit_geometry()
        super().hideEvent(event)