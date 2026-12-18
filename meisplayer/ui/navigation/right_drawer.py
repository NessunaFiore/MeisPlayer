"""Columna derecha persistente para Cola de reproducción y Letras (Hito 3).

Se despliega a la derecha del contenido principal redimensionándolo sin
alterar el tamaño de la barra de navegación izquierda, y permanece visible
en todas las pestañas (Reproductor, Explorar, Descarga, etc.) hasta que
el usuario la oculta.
"""

from typing import Callable, List, Optional

from PySide6.QtCore import QModelIndex, QPoint, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPixmap, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListView,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from meisplayer.config.i18n import tr
from meisplayer.library.tags import TrackInfo
from meisplayer.lyrics import LrcDocument, find_active_index
from meisplayer.ui.delegates import ACTIVE_ROLE, CoverPixmapCache, LibraryTrackDelegate, TRACK_ROLE
from meisplayer.ui.icons import make_player_icon, theme_color
from meisplayer.ui.theme.palette import live_theme_bus

_LYRIC_TIME_ROLE = Qt.ItemDataRole.UserRole


class RightSideDrawer(QFrame):
    """Panel derecho desplegable (modos: 'queue' y 'lyrics')."""

    queue_track_activated = Signal(int)  # índice en upcoming
    queue_context_menu_requested = Signal(int, object)  # (row, QPoint global)
    lyric_seek_requested = Signal(int)  # ms
    visibility_changed = Signal(bool, str)  # (visible, mode)

    DRAWER_WIDTH = 330

    def __init__(
        self,
        cover_cache: CoverPixmapCache,
        request_thumb: Callable[[str, str], None],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("rightSideDrawer")
        self.setFixedWidth(self.DRAWER_WIDTH)
        self._mode: str = "queue"
        self._doc = LrcDocument()
        self._active_lyric_row = -1
        self._cover_cache = cover_cache
        self._request_thumb = request_thumb

        self._build_ui()
        self.apply_theme()
        live_theme_bus.theme_changed.connect(lambda _t="": self.apply_theme())
        self.setVisible(False)

    @property
    def mode(self) -> str:
        return self._mode

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(6)

        self.btn_mode_queue = QPushButton(tr("queue_btn"), self)
        self.btn_mode_queue.setCheckable(True)
        self.btn_mode_queue.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_mode_queue.clicked.connect(lambda: self.open_mode("queue"))

        self.btn_mode_lyrics = QPushButton(tr("lyrics_btn"), self)
        self.btn_mode_lyrics.setCheckable(True)
        self.btn_mode_lyrics.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_mode_lyrics.clicked.connect(lambda: self.open_mode("lyrics"))

        self.btn_close = QPushButton(self)
        self.btn_close.setFixedSize(28, 28)
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.clicked.connect(self.close_drawer)

        header.addWidget(self.btn_mode_queue)
        header.addWidget(self.btn_mode_lyrics)
        header.addStretch(1)
        header.addWidget(self.btn_close)
        root.addLayout(header)

        self._stack = QStackedWidget(self)
        self._stack.setStyleSheet("background: transparent;")

        # [0] Cola de reproducción
        self.queue_model = QStandardItemModel(self)
        self.queue_view = QListView(self)
        self.queue_view.setModel(self.queue_model)
        self.queue_view.setMouseTracking(True)
        self.queue_view.setUniformItemSizes(True)
        self.queue_view.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.queue_view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.queue_view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.queue_view.setFrameShape(QListView.Shape.NoFrame)
        self.queue_view.setStyleSheet("QListView{background:transparent;border:none;outline:none;}")
        self.queue_view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.queue_view.setItemDelegate(
            LibraryTrackDelegate(
                self._cover_cache,
                self._request_thumb,
                self.queue_view,
                on_more_clicked=lambda idx, pos: self.queue_context_menu_requested.emit(
                    idx.row(), pos
                ),
                show_index=True,
            )
        )
        self.queue_view.doubleClicked.connect(
            lambda idx: self.queue_track_activated.emit(idx.row())
        )
        self.queue_view.customContextMenuRequested.connect(self._on_queue_menu)
        self._stack.addWidget(self.queue_view)

        # [1] Letras sincronizadas con portada grande y título abajo
        lyrics_wrap = QWidget(self)
        lyrics_wrap.setStyleSheet("background: transparent;")
        ll = QVBoxLayout(lyrics_wrap)
        ll.setContentsMargins(0, 4, 0, 0)
        ll.setSpacing(8)

        self.lbl_lyrics_cover = QLabel(lyrics_wrap)
        self.lbl_lyrics_cover.setFixedSize(184, 184)
        self.lbl_lyrics_cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_lyrics_cover.setStyleSheet(
            f"background: {theme_color('field', '#281F33')}; border-radius: 12px;"
        )
        ll.addWidget(self.lbl_lyrics_cover, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.lbl_lyrics_track = QLabel("", lyrics_wrap)
        self.lbl_lyrics_track.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_lyrics_track.setWordWrap(True)
        self.lbl_lyrics_track.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.lbl_lyrics_track.setStyleSheet("background: transparent;")
        ll.addWidget(self.lbl_lyrics_track)

        self.lbl_lyrics_artist = QLabel("", lyrics_wrap)
        self.lbl_lyrics_artist.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_lyrics_artist.setWordWrap(True)
        self.lbl_lyrics_artist.setFont(QFont("Segoe UI", 9))
        self.lbl_lyrics_artist.setStyleSheet("background: transparent;")
        ll.addWidget(self.lbl_lyrics_artist)

        self.lyrics_model = QStandardItemModel(self)
        self.lyrics_view = QListView(lyrics_wrap)
        self.lyrics_view.setModel(self.lyrics_model)
        self.lyrics_view.setWordWrap(True)
        self.lyrics_view.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.lyrics_view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.lyrics_view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.lyrics_view.setFrameShape(QListView.Shape.NoFrame)
        self.lyrics_view.setStyleSheet("QListView{background:transparent;border:none;outline:none;}")
        self.lyrics_view.clicked.connect(self._on_lyric_clicked)
        ll.addWidget(self.lyrics_view, 1)
        self._stack.addWidget(lyrics_wrap)

        root.addWidget(self._stack, 1)

    def toggle_mode(self, mode: str) -> None:
        if self.isVisible() and self._mode == mode:
            self.close_drawer()
        else:
            self.open_mode(mode)

    def open_mode(self, mode: str) -> None:
        self._mode = "lyrics" if mode == "lyrics" else "queue"
        self._stack.setCurrentIndex(1 if self._mode == "lyrics" else 0)
        self.btn_mode_queue.setChecked(self._mode == "queue")
        self.btn_mode_lyrics.setChecked(self._mode == "lyrics")
        self.setVisible(True)
        self.visibility_changed.emit(True, self._mode)

    def close_drawer(self) -> None:
        self.setVisible(False)
        self.btn_mode_queue.setChecked(False)
        self.btn_mode_lyrics.setChecked(False)
        self.visibility_changed.emit(False, self._mode)

    def set_queue_tracks(self, tracks: List[TrackInfo], current_path: str = "") -> None:
        self.queue_model.clear()
        for trk in tracks:
            item = QStandardItem()
            item.setEditable(False)
            item.setData(trk, TRACK_ROLE)
            item.setData(bool(current_path and trk.path == current_path), ACTIVE_ROLE)
            self.queue_model.appendRow(item)

    def _set_lyrics_cover(self, cover_bytes: Optional[bytes]) -> None:
        side = 184
        pix = QPixmap()
        if cover_bytes and pix.loadFromData(cover_bytes):
            scaled = pix.scaled(
                side, side,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            out = QPixmap(side, side)
            out.fill(Qt.GlobalColor.transparent)
            p = QPainter(out)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            path = QPainterPath()
            path.addRoundedRect(0, 0, side, side, 12, 12)
            p.setClipPath(path)
            p.drawPixmap(0, 0, scaled)
            p.end()
            self.lbl_lyrics_cover.setPixmap(out)
        else:
            self.lbl_lyrics_cover.setPixmap(
                make_player_icon("music", theme_color("secondary", "#b0a4bd"), 56).pixmap(56, 56)
            )

    def set_lyrics(
        self,
        title: str,
        artist: str,
        doc: Optional[LrcDocument],
        cover_bytes: Optional[bytes] = None,
    ) -> None:
        self._doc = doc or LrcDocument()
        self._active_lyric_row = -1
        self._set_lyrics_cover(cover_bytes)
        self.lbl_lyrics_track.setText(title or "")
        self.lbl_lyrics_artist.setText(artist or "")
        self.lyrics_model.clear()

        base_font = QFont("Segoe UI", 11)
        dim_color = QColor(theme_color("secondary", "#b0a4bd"))
        fg_color = QColor(theme_color("foreground", "#ffffff"))

        if self._doc.is_synced:
            for line in self._doc.lines:
                it = QStandardItem(line.text or "...")
                it.setEditable(False)
                it.setFont(base_font)
                it.setForeground(dim_color)
                it.setData(line.time_ms, _LYRIC_TIME_ROLE)
                self.lyrics_model.appendRow(it)
        elif self._doc.unsynced:
            for text in self._doc.unsynced:
                it = QStandardItem(text)
                it.setEditable(False)
                it.setFont(base_font)
                it.setForeground(fg_color)
                self.lyrics_model.appendRow(it)
        else:
            it = QStandardItem(tr("no_lyrics"))
            it.setEditable(False)
            it.setFont(base_font)
            it.setForeground(dim_color)
            self.lyrics_model.appendRow(it)

    def update_lyric_position(self, pos_ms: int) -> None:
        if not self._doc.is_synced:
            return
        idx = find_active_index(self._doc.times, max(0, pos_ms))
        if idx == self._active_lyric_row:
            return
        old = self._active_lyric_row
        self._active_lyric_row = idx

        dim_color = QColor(theme_color("secondary", "#b0a4bd"))
        fg_color = QColor(theme_color("foreground", "#ffffff"))
        if 0 <= old < self.lyrics_model.rowCount():
            it = self.lyrics_model.item(old)
            it.setFont(QFont("Segoe UI", 11))
            it.setForeground(dim_color)
        if 0 <= idx < self.lyrics_model.rowCount():
            it = self.lyrics_model.item(idx)
            it.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
            it.setForeground(fg_color)
            self.lyrics_view.scrollTo(
                self.lyrics_model.index(idx, 0),
                QListView.ScrollHint.PositionAtCenter,
            )

    def _on_queue_menu(self, pos: QPoint) -> None:
        idx = self.queue_view.indexAt(pos)
        if idx.isValid():
            self.queue_context_menu_requested.emit(idx.row(), self.queue_view.viewport().mapToGlobal(pos))

    def _on_lyric_clicked(self, index: QModelIndex) -> None:
        ms = index.data(_LYRIC_TIME_ROLE)
        if isinstance(ms, int):
            self.lyric_seek_requested.emit(ms)

    def apply_theme(self) -> None:
        bg = theme_color("sidebar", theme_color("background", "#1B0B1C"))
        outline = theme_color("outline", "#3A2D47")
        fg = theme_color("foreground", "#FFFFFF")
        accent = theme_color("accent", "#E879B9")
        accent_fg = theme_color("accent_foreground", "#141414")
        field = theme_color("field", "#281F33")
        hover = theme_color("hover", "#35172F")

        self.setStyleSheet(
            f"QFrame#rightSideDrawer {{ background-color: {bg}; border-left: 1px solid {outline}; }}"
        )
        tab_css = (
            f"QPushButton {{ background: {field}; color: {fg}; border: 1px solid {outline}; "
            "border-radius: 7px; padding: 5px 12px; font-weight: 600; }}"
            f"QPushButton:hover {{ background: {hover}; }}"
            f"QPushButton:checked {{ background: {accent}; color: {accent_fg}; border-color: {accent}; }}"
        )
        self.btn_mode_queue.setStyleSheet(tab_css)
        self.btn_mode_lyrics.setStyleSheet(tab_css)
        self.btn_close.setIcon(make_player_icon("close", fg, 15))
        self.btn_close.setStyleSheet(
            "QPushButton{background:transparent;border:none;border-radius:14px;}"
            f"QPushButton:hover{{background:{hover};}}"
        )
        self.lbl_lyrics_track.setStyleSheet(f"color: {fg}; background: transparent;")
        self.lbl_lyrics_artist.setStyleSheet(
            f"color: {theme_color('secondary', '#b0a4bd')}; background: transparent;"
        )
        self.lbl_lyrics_cover.setStyleSheet(
            f"background: {field}; border-radius: 12px;"
        )
        self.queue_view.viewport().update()
