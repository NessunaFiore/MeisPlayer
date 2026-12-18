"""Mini reproductor persistente anclado abajo fuera de Reproductor (Hito 3).

Incluye:
- Portada, título y artista (con marquee).
- Controles: Aleatorio, Anterior, Play/Pausa, Siguiente.
- Barra de progreso clicable y arrastrable (SafeSlider) con tiempos.
- Botones de Letra, Cola (abren la columna derecha), '...' (menú contextual) y X.
- Tinte con el color predominante de la portada con transición animada suave.
"""

from typing import Optional

from PySide6.QtCore import QEasingCurve, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from meisplayer.config.i18n import tr
from meisplayer.library.covers import dominant_color_from_bytes
from meisplayer.ui.icons import make_player_icon, theme_color
from meisplayer.ui.marquee_label import MarqueeLabel
from meisplayer.ui.widgets.safe_controls import SafeSlider


def _fmt(ms: int) -> str:
    s = int(max(0, ms) // 1000)
    return f"{s // 60}:{s % 60:02d}"


class PersistentMiniPlayerBar(QFrame):
    """
    Barra compacta persistente visible en todas las pestañas menos Reproductor
    mientras haya música reproduciéndose o en pausa.
    """

    play_pause_clicked = Signal()
    prev_clicked = Signal()
    next_clicked = Signal()
    shuffle_clicked = Signal()
    favorite_clicked = Signal()
    lyrics_clicked = Signal()
    queue_clicked = Signal()
    floating_window_clicked = Signal()
    seek_requested = Signal(int)
    dismiss_clicked = Signal()
    open_player_clicked = Signal()
    context_menu_requested = Signal(object)  # QPoint global

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("persistentMiniPlayer")
        self.setFixedHeight(78)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(
            lambda pos: self.context_menu_requested.emit(self.mapToGlobal(pos))
        )

        self._playing = False
        self._shuffle = False
        self._is_favorite = False
        self._has_track = False
        self._dismissed = False
        self._on_player_tab = True
        self._seeking = False
        self._drawer_mode: Optional[str] = None

        self._base_bg = QColor(theme_color("action_bar", theme_color("background", "#1A0B1B")))
        self._tint_color = QColor(self._base_bg)
        self._tint_anim = QVariantAnimation(self)
        self._tint_anim.setDuration(350)
        self._tint_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._tint_anim.valueChanged.connect(self._on_tint_step)

        self._build_ui()
        self.apply_theme()
        self.setVisible(False)

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(12)

        # Izquierda: portada + título/artista
        self.btn_cover = QPushButton(self)
        self.btn_cover.setObjectName("miniCoverButton")
        self.btn_cover.setFixedSize(50, 50)
        self.btn_cover.setIconSize(QSize(50, 50))
        self.btn_cover.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cover.clicked.connect(self.open_player_clicked.emit)
        layout.addWidget(self.btn_cover)

        meta_widget = QWidget(self)
        meta_widget.setStyleSheet("background: transparent;")
        meta_layout = QVBoxLayout(meta_widget)
        meta_layout.setContentsMargins(0, 0, 0, 0)
        meta_layout.setSpacing(2)

        self.lbl_title = MarqueeLabel(tr("nothing"), theme_color("foreground", "#ffffff"))
        self.lbl_title.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self.lbl_artist = MarqueeLabel("", theme_color("secondary", "#b0a4bd"))
        self.lbl_artist.setFont(QFont("Segoe UI", 8))

        meta_layout.addWidget(self.lbl_title)
        meta_layout.addWidget(self.lbl_artist)
        layout.addWidget(meta_widget, 1)

        # Centro: controles + barra de progreso
        center = QVBoxLayout()
        center.setContentsMargins(0, 0, 0, 0)
        center.setSpacing(4)

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(6)
        controls.addStretch(1)

        self.btn_shuffle = QPushButton(self)
        self.btn_prev = QPushButton(self)
        self.btn_play = QPushButton(self)
        self.btn_next = QPushButton(self)

        for btn in (self.btn_shuffle, self.btn_prev, self.btn_next):
            btn.setFixedSize(30, 30)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setObjectName("miniControlButton")

        self.btn_play.setFixedSize(34, 34)
        self.btn_play.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_play.setObjectName("miniPlayButton")

        self.btn_shuffle.clicked.connect(self.shuffle_clicked.emit)
        self.btn_prev.clicked.connect(self.prev_clicked.emit)
        self.btn_play.clicked.connect(self.play_pause_clicked.emit)
        self.btn_next.clicked.connect(self.next_clicked.emit)

        for btn in (self.btn_shuffle, self.btn_prev, self.btn_play, self.btn_next):
            controls.addWidget(btn)
        controls.addStretch(1)
        center.addLayout(controls)

        seek_row = QHBoxLayout()
        seek_row.setContentsMargins(0, 0, 0, 0)
        seek_row.setSpacing(6)
        self.lbl_pos = QLabel("0:00", self)
        self.lbl_pos.setStyleSheet("font-size: 8pt; background: transparent;")
        self.lbl_dur = QLabel("0:00", self)
        self.lbl_dur.setStyleSheet("font-size: 8pt; background: transparent;")
        self.seek = SafeSlider(Qt.Orientation.Horizontal, self)
        self.seek.setRange(0, 0)
        self.seek.setMinimumWidth(180)
        self.seek.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.seek.sliderMoved.connect(lambda v: self.lbl_pos.setText(_fmt(v)))
        self.seek.value_committed.connect(self._on_seek_committed)

        seek_row.addWidget(self.lbl_pos)
        seek_row.addWidget(self.seek, 1)
        seek_row.addWidget(self.lbl_dur)
        center.addLayout(seek_row)
        layout.addLayout(center, 2)

        # Derecha: favorito, letra, cola, ventana flotante, '...', cerrar X
        right = QHBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(4)
        right.addStretch(1)

        self.btn_favorite = QPushButton(self)
        self.btn_lyrics = QPushButton(self)
        self.btn_queue = QPushButton(self)
        self.btn_floating = QPushButton(self)
        self.btn_more = QPushButton(self)
        self.btn_dismiss = QPushButton(self)

        for btn in (
            self.btn_favorite,
            self.btn_lyrics,
            self.btn_queue,
            self.btn_floating,
            self.btn_more,
            self.btn_dismiss,
        ):
            btn.setFixedSize(30, 30)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setObjectName("miniControlButton")

        self.btn_favorite.clicked.connect(self.favorite_clicked.emit)
        self.btn_lyrics.clicked.connect(self.lyrics_clicked.emit)
        self.btn_queue.clicked.connect(self.queue_clicked.emit)
        self.btn_floating.clicked.connect(self.floating_window_clicked.emit)
        self.btn_more.clicked.connect(
            lambda: self.context_menu_requested.emit(
                self.btn_more.mapToGlobal(self.btn_more.rect().topLeft())
            )
        )
        self.btn_dismiss.clicked.connect(self._on_dismiss)

        for btn in (
            self.btn_favorite,
            self.btn_lyrics,
            self.btn_queue,
            self.btn_floating,
            self.btn_more,
            self.btn_dismiss,
        ):
            right.addWidget(btn)
        layout.addLayout(right, 1)

    def _on_seek_committed(self, value: int) -> None:
        self._seeking = False
        self.seek_requested.emit(int(value))

    def _on_dismiss(self) -> None:
        self._dismissed = True
        self._update_visibility()
        self.dismiss_clicked.emit()

    def _animate_tint_to(self, target: QColor) -> None:
        self._tint_anim.stop()
        self._tint_anim.setStartValue(QColor(self._tint_color))
        self._tint_anim.setEndValue(QColor(target))
        self._tint_anim.start()

    def _on_tint_step(self, value) -> None:
        if isinstance(value, QColor):
            self._tint_color = value
            self.update()

    def set_track(
        self,
        title: Optional[str],
        artist: Optional[str],
        cover_bytes: Optional[bytes],
    ) -> None:
        if not title:
            self._has_track = False
            self.lbl_title.setText(tr("nothing"))
            self.lbl_artist.setText("")
            self._set_cover(None)
            self._animate_tint_to(self._base_bg)
            self._update_visibility()
            return

        self._has_track = True
        self._dismissed = False
        self.lbl_title.setText(title)
        self.lbl_artist.setText(artist or "")
        self._set_cover(cover_bytes)
        target = dominant_color_from_bytes(cover_bytes) if cover_bytes else self._base_bg
        self._animate_tint_to(target)
        self._update_visibility()

    def set_playing(self, playing: bool) -> None:
        self._playing = bool(playing)
        if self._playing and self._has_track:
            self._dismissed = False
        self._refresh_icons()
        self._update_visibility()

    def set_shuffle(self, enabled: bool) -> None:
        self._shuffle = bool(enabled)
        self._refresh_icons()

    def set_favorite(self, is_favorite: bool) -> None:
        self._is_favorite = bool(is_favorite)
        self._refresh_icons()

    def set_drawer_state(self, visible: bool, mode: str) -> None:
        self._drawer_mode = mode if visible else None
        self._refresh_icons()

    def set_position(self, pos_ms: int, dur_ms: int) -> None:
        if self.seek.maximum() != max(0, dur_ms):
            self.seek.setRange(0, max(0, dur_ms))
            self.lbl_dur.setText(_fmt(dur_ms))
        if not self._seeking and not self.seek.is_dragging:
            self.seek.setValue(max(0, pos_ms))
            self.lbl_pos.setText(_fmt(pos_ms))

    def set_on_player_tab(self, on_player: bool) -> None:
        self._on_player_tab = bool(on_player)
        self._update_visibility()

    def _update_visibility(self) -> None:
        should_show = self._has_track and not self._dismissed and not self._on_player_tab
        self.setVisible(should_show)

    def _set_cover(self, cover_bytes: Optional[bytes]) -> None:
        pix = QPixmap()
        if cover_bytes and pix.loadFromData(cover_bytes):
            scaled = pix.scaled(
                50, 50,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            out = QPixmap(50, 50)
            out.fill(Qt.GlobalColor.transparent)
            p = QPainter(out)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            path = QPainterPath()
            path.addRoundedRect(0, 0, 50, 50, 6, 6)
            p.setClipPath(path)
            p.drawPixmap(0, 0, scaled)
            p.end()
            self.btn_cover.setIcon(out)
        else:
            self.btn_cover.setIcon(make_player_icon("nav", theme_color("icon", "#e6e6e6"), 24))

    def _refresh_icons(self) -> None:
        fg = theme_color("foreground", "#ffffff")
        muted = theme_color("secondary", "#b0a4bd")
        accent = theme_color("accent", "#e879b9")
        accent_fg = theme_color("accent_foreground", "#141414")

        self.btn_shuffle.setIcon(
            make_player_icon("shuffle", accent if self._shuffle else muted, 16, active=self._shuffle)
        )
        self.btn_prev.setIcon(make_player_icon("prev", fg, 16))
        self.btn_play.setIcon(
            make_player_icon("pause" if self._playing else "play", accent_fg, 16)
        )
        self.btn_next.setIcon(make_player_icon("next", fg, 16))
        self.btn_favorite.setIcon(
            make_player_icon(
                "heart_filled" if self._is_favorite else "heart",
                accent if self._is_favorite else fg,
                16,
            )
        )
        self.btn_favorite.setToolTip(
            "Quitar de Favoritos" if self._is_favorite else "Añadir a Favoritos"
        )
        self.btn_lyrics.setIcon(
            make_player_icon(
                "lyrics",
                accent if self._drawer_mode == "lyrics" else fg,
                16,
                active=self._drawer_mode == "lyrics",
            )
        )
        self.btn_queue.setIcon(
            make_player_icon(
                "queue",
                accent if self._drawer_mode == "queue" else fg,
                16,
                active=self._drawer_mode == "queue",
            )
        )
        self.btn_floating.setIcon(make_player_icon("mini", fg, 16))
        self.btn_floating.setToolTip(tr("mini_btn"))
        self.btn_more.setIcon(make_player_icon("more", fg, 16))
        self.btn_dismiss.setIcon(make_player_icon("close", fg, 14))

        self.btn_shuffle.setToolTip(tr("shuffle"))
        self.btn_prev.setToolTip(tr("prev"))
        self.btn_play.setToolTip(tr("pause") if self._playing else tr("play"))
        self.btn_next.setToolTip(tr("next"))
        self.btn_lyrics.setToolTip(tr("lyrics_btn"))
        self.btn_queue.setToolTip(tr("queue_btn"))

    def apply_theme(self) -> None:
        self._base_bg = QColor(theme_color("action_bar", theme_color("background", "#1A0B1B")))
        if not self._has_track:
            self._tint_color = QColor(self._base_bg)
        accent = theme_color("accent", "#e879b9")
        accent_fg = theme_color("accent_foreground", "#141414")
        fg = theme_color("foreground", "#ffffff")
        secondary = theme_color("secondary", "#b0a4bd")
        outline = theme_color("outline", "#3a2d47")

        self.setStyleSheet(
            f"QFrame#persistentMiniPlayer {{ background: transparent; border-top: 1px solid {outline}; }}"
            "QPushButton#miniCoverButton { border: none; border-radius: 6px; background: rgba(255,255,255,0.08); padding: 0; }"
            "QPushButton#miniControlButton { background: transparent; border: none; border-radius: 15px; }"
            "QPushButton#miniControlButton:hover { background: rgba(255,255,255,0.14); }"
            f"QPushButton#miniPlayButton {{ background: {accent}; color: {accent_fg}; border: none; border-radius: 17px; }}"
            "QPushButton#miniPlayButton:hover { opacity: 0.92; }"
        )
        self.lbl_title.setTextColor(fg)
        self.lbl_artist.setTextColor(secondary)
        self.lbl_pos.setStyleSheet(f"color: {secondary}; font-size: 8pt; background: transparent;")
        self.lbl_dur.setStyleSheet(f"color: {secondary}; font-size: 8pt; background: transparent;")
        self.seek.setStyleSheet(SafeSlider.build_stylesheet(accent=accent, handle=fg, groove_height=3, handle_size=10))
        self._refresh_icons()
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        grad = QLinearGradient(0, 0, self.width(), 0)
        grad.setColorAt(0.0, self._tint_color.lighter(108))
        grad.setColorAt(0.55, self._tint_color)
        grad.setColorAt(1.0, self._base_bg)
        p.fillRect(self.rect(), grad)
        super().paintEvent(event)
