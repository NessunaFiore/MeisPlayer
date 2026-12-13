"""Página 'Reproductor' (F1 + Biblioteca Canciones/Álbumes/Artistas + Cola + Letras + Mini-Player)."""

import os
import threading
from typing import Dict, List, Optional

from PySide6.QtCore import QModelIndex, QObject, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPixmap,
    QRadialGradient,
    QStandardItem,
    QStandardItemModel,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QMenu,
    QPushButton,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from meisplayer.library import (
    AUDIO_EXTENSIONS,
    Album,
    Artist,
    LibraryStore,
    TrackInfo,
    dominant_color_from_bytes,
    ensure_notification_cover,
    ensure_thumbnail,
    filter_tracks,
    group_albums,
    group_artists,
    has_thumbnail,
    is_audio_file,
    read_cover,
    read_track,
    scan_folder,
)
from meisplayer.player import PlayQueue
from meisplayer.player.engine import PlayerEngine
from meisplayer.ui.delegates import (
    ACTIVE_ROLE,
    ALBUM_ROLE,
    ARTIST_ROLE,
    TRACK_ROLE,
    AlbumGridDelegate,
    ArtistGridDelegate,
    CoverPixmapCache,
    LibraryTrackDelegate,
)
from meisplayer.ui.icons import make_player_icon, theme_color
from meisplayer.ui.lyrics_view import LyricsView
from meisplayer.ui.marquee_label import MarqueeLabel
from meisplayer.ui.mini_player import MiniPlayerWindow
from meisplayer.ui.strings import t


def _fmt(ms: float) -> str:
    s = int(max(0, ms) // 1000)
    return f"{s // 60}:{s % 60:02d}"


def _norm_path(p: str) -> str:
    return os.path.normpath(p)


class _ScanWorker(QObject):
    batch = Signal(list)
    finished = Signal(str, list)

    def __init__(self, src, known_mtimes: Optional[Dict[str, float]] = None):
        super().__init__()
        self._src = src
        self._known = known_mtimes or {}
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def run(self):
        batch: List[TrackInfo] = []
        seen = set()
        folder = self._src if isinstance(self._src, str) else ""
        try:
            paths = scan_folder(self._src, self._cancel.is_set) if folder else iter(self._src)
            for p in paths:
                if self._cancel.is_set():
                    return
                np = _norm_path(p)
                seen.add(np)
                try:
                    mtime = os.path.getmtime(np)
                except OSError:
                    mtime = 0.0
                if np in self._known and abs(self._known[np] - mtime) < 0.01:
                    continue
                batch.append(read_track(np))
                if len(batch) >= 25:
                    self.batch.emit(batch)
                    batch = []
            if batch and not self._cancel.is_set():
                self.batch.emit(batch)
            removed = [p for p in self._known if p not in seen] if folder else []
            if not self._cancel.is_set():
                self.finished.emit(folder, removed)
        except Exception:
            self.finished.emit(folder, [])


class _ThumbWorker(QObject):
    ready = Signal(str)

    def __init__(self):
        super().__init__()
        self._pending: List[tuple] = []
        self._seen = set()
        self._lock = threading.Lock()
        self._running = False
        self._stop = False

    def request(self, path: str, cover_key: str):
        if not cover_key or has_thumbnail(cover_key):
            return
        with self._lock:
            if cover_key in self._seen:
                return
            self._seen.add(cover_key)
            self._pending.append((path, cover_key))
            if not self._running:
                self._running = True
                threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while not self._stop:
            with self._lock:
                if not self._pending:
                    self._running = False
                    return
                path, key = self._pending.pop(0)
            data = read_cover(path)
            if ensure_thumbnail(key, data):
                self.ready.emit(key)

    def stop(self):
        self._stop = True


class PlayerPage(QWidget):
    track_changed = Signal(object, object)
    playing_changed = Signal(bool)
    seeked = Signal(int)
    sidebar_tint_changed = Signal(object)  # QColor | None

    def __init__(self, parent=None, store: Optional[LibraryStore] = None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.store = store or LibraryStore()
        self.engine = PlayerEngine(self)
        self.queue: PlayQueue[TrackInfo] = PlayQueue()
        self._all_tracks: List[TrackInfo] = []
        self._tracks_by_path: Dict[str, TrackInfo] = {}
        self._albums: List[Album] = []
        self._artists: List[Artist] = []
        self._current_cover_bytes: Optional[bytes] = None
        self._dominant_color: Optional[QColor] = None
        self._seeking = False
        self._showing_queue = False
        self._cover_px = 52
        self._lyrics_layout_active = False
        self._pending_seek_ms = 0
        self._last_saved_pos_s = -1
        self._workers: List[_ScanWorker] = []
        self._cover_cache = CoverPixmapCache()
        self._thumb_worker = _ThumbWorker()
        self._thumb_worker.ready.connect(self._on_thumb_ready, Qt.ConnectionType.QueuedConnection)
        self._mini: Optional[MiniPlayerWindow] = None

        self._restore_settings()
        self._build_ui()
        self._connect_signals()
        self._load_persisted_library()
        self.retranslate()

    def _restore_settings(self):
        self.queue.set_shuffle(bool(self.store.get("shuffle", False)))
        rep = self.store.get("repeat_mode", "off")
        if rep in ("off", "all", "one"):
            self.queue.set_repeat_mode(rep)
        vol = self.store.get("volume", 70)
        try:
            self.engine.set_volume(float(vol) / 100.0)
        except Exception:
            pass

    def _slider_css(self) -> str:
        accent = theme_color("accent", "#e879b9")
        return (
            "QSlider{background:transparent;border:none;}"
            "QSlider::groove:horizontal{height:4px;background:rgba(255,255,255,0.18);border-radius:2px;}"
            f"QSlider::sub-page:horizontal{{height:4px;background:{accent};border-radius:2px;}}"
            "QSlider::handle:horizontal{width:12px;height:12px;margin:-4px 0;border-radius:6px;background:#ffffff;border:none;}"
        )

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 8, 20, 12)
        root.setSpacing(4)

        # ---- 1. BARRA DEL REPRODUCTOR (ARRIBA) ----
        bar_wrap = QWidget()
        bar_wrap.setObjectName("playerBar")
        bar_wrap.setStyleSheet("QWidget#playerBar, QWidget#barWrapper{background:transparent;}")
        bwl = QVBoxLayout(bar_wrap)
        bwl.setContentsMargins(6, 0, 6, 0)
        bwl.setSpacing(0)

        bar = QHBoxLayout()
        bar.setSpacing(12)

        self.cover = QPushButton()
        self.cover.setFixedSize(52, 52)
        self.cover.setIconSize(QSize(52, 52))
        self.cover.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cover.setStyleSheet("QPushButton{border:none;border-radius:6px;background:rgba(255,255,255,0.06);padding:0;}")
        bar.addWidget(self.cover)

        self._meta_widget = QWidget()
        meta = QVBoxLayout(self._meta_widget)
        meta.setContentsMargins(0, 0, 0, 0)
        meta.setSpacing(1)
        self.lbl_title = MarqueeLabel("", theme_color("foreground", "#ffffff"))
        self.lbl_title.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self.lbl_artist = MarqueeLabel("", theme_color("secondary", "#b0a4bd"))
        self.lbl_artist.setFont(QFont("Segoe UI", 8))
        meta.addWidget(self.lbl_title)
        meta.addWidget(self.lbl_artist)
        bar.addWidget(self._meta_widget, 1)

        self._center_widget = QWidget()
        center = QVBoxLayout(self._center_widget)
        center.setContentsMargins(0, 0, 0, 0)
        center.setSpacing(4)
        ctrl = QHBoxLayout()
        ctrl.setSpacing(6)
        ctrl.addStretch(1)
        self.btn_shuffle = QPushButton()
        self.btn_prev = QPushButton()
        self.btn_play = QPushButton()
        self.btn_next = QPushButton()
        self.btn_repeat = QPushButton()
        for b in (self.btn_shuffle, self.btn_prev, self.btn_next, self.btn_repeat):
            b.setFixedSize(32, 32)
            b.setStyleSheet("QPushButton{background:transparent;border:none;border-radius:16px;}QPushButton:hover{background:rgba(255,255,255,0.1);}")
        self.btn_play.setFixedSize(38, 38)
        accent = theme_color("accent", "#e879b9")
        accent_fg = theme_color("accent_foreground", "#141414")
        self.btn_play.setStyleSheet(
            f"QPushButton{{background:{accent};color:{accent_fg};border:none;border-radius:19px;}}"
            "QPushButton:hover{opacity:0.9;}"
        )
        for b in (self.btn_shuffle, self.btn_prev, self.btn_play, self.btn_next, self.btn_repeat):
            ctrl.addWidget(b)
        ctrl.addStretch(1)
        center.addLayout(ctrl)

        seek_row = QHBoxLayout()
        seek_row.setSpacing(8)
        self.lbl_pos = QLabel("0:00")
        self.lbl_pos.setStyleSheet("background: transparent;")
        self.lbl_dur = QLabel("0:00")
        self.lbl_dur.setStyleSheet("background: transparent;")
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        self.seek.setMinimumWidth(240)
        self.seek.setStyleSheet(self._slider_css())
        seek_row.addStretch(0)
        seek_row.addWidget(self.lbl_pos)
        seek_row.addWidget(self.seek, 1)
        seek_row.addWidget(self.lbl_dur)
        seek_row.addStretch(0)
        self._seek_row = seek_row
        center.addLayout(seek_row)
        bar.addWidget(self._center_widget, 2)

        self._right_widget = QWidget()
        right = QHBoxLayout(self._right_widget)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(4)
        self.btn_lyrics = QPushButton()
        self.btn_queue_jump = QPushButton()
        self.btn_vol_icon = QPushButton()
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(int(self.engine.volume() * 100))
        self.volume.setFixedWidth(90)
        self.volume.setStyleSheet(self._slider_css())
        self.btn_mini = QPushButton()
        self.btn_fullscreen = QPushButton()
        for b in (self.btn_lyrics, self.btn_queue_jump, self.btn_vol_icon, self.btn_mini, self.btn_fullscreen):
            b.setFixedSize(30, 30)
            b.setStyleSheet("QPushButton{background:transparent;border:none;border-radius:15px;}QPushButton:hover{background:rgba(255,255,255,0.1);}")
        right.addWidget(self.btn_lyrics)
        right.addWidget(self.btn_queue_jump)
        right.addWidget(self.btn_vol_icon)
        right.addWidget(self.volume)
        right.addWidget(self.btn_mini)
        right.addWidget(self.btn_fullscreen)
        bar.addWidget(self._right_widget, 1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self._bar_h = bar
        self._bar_normal = QWidget()
        nl = QVBoxLayout(self._bar_normal)
        nl.setContentsMargins(0, 0, 0, 0)
        nl.addLayout(bar)

        self._bar_lyrics = QWidget()
        self._bar_lv = QVBoxLayout(self._bar_lyrics)
        self._bar_lv.setContentsMargins(0, 0, 0, 0)
        self._bar_lv.setSpacing(3)
        self._bar_lyrics.setVisible(False)

        for w_ in (self._bar_normal, self._bar_lyrics, self._meta_widget, self._center_widget, self._right_widget):
            w_.setObjectName("barWrapper")

        bwl.addWidget(self._bar_normal)
        bwl.addWidget(self._bar_lyrics)
        root.addWidget(bar_wrap)

        # ---- 2. CONTENIDO CENTRAL (Canciones / Álbumes / Artistas / Cola / Letras) ----
        self._main_stack = QStackedWidget()
        self._main_stack.setStyleSheet("background: transparent;")
        self._content_stack = QStackedWidget()
        self._content_stack.setStyleSheet("background: transparent;")

        # [0] Canciones
        songs_wrap = QWidget()
        songs_wrap.setStyleSheet("background: transparent;")
        swl = QVBoxLayout(songs_wrap)
        swl.setContentsMargins(0, 0, 0, 0)
        self.songs_model = QStandardItemModel(self)
        self.songs_view = self._make_track_list(self.songs_model)
        self.hint = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.hint.setWordWrap(True)
        swl.addWidget(self.songs_view, 1)
        swl.addWidget(self.hint)
        self._content_stack.addWidget(songs_wrap)

        # [1] Álbumes (grid -> canciones del álbum)
        self._album_inner = QStackedWidget()
        self.albums_model = QStandardItemModel(self)
        self.albums_grid = self._make_card_grid(self.albums_model)
        self.albums_grid.setItemDelegate(
            AlbumGridDelegate(self._cover_cache, self._thumb_worker.request, self.albums_grid)
        )
        self.album_tracks_model = QStandardItemModel(self)
        self.album_tracks_view = self._make_track_list(self.album_tracks_model)
        self._album_inner.addWidget(self.albums_grid)
        self._album_inner.addWidget(self.album_tracks_view)
        self._content_stack.addWidget(self._album_inner)

        # [2] Artistas (grid igual que álbumes -> canciones del artista)
        self._artist_inner = QStackedWidget()
        self.artists_model = QStandardItemModel(self)
        self.artists_grid = self._make_card_grid(self.artists_model)
        self.artists_grid.setItemDelegate(
            ArtistGridDelegate(self._cover_cache, self._thumb_worker.request, self.artists_grid)
        )
        self.artist_tracks_model = QStandardItemModel(self)
        self.artist_tracks_view = self._make_track_list(self.artist_tracks_model)
        self._artist_inner.addWidget(self.artists_grid)
        self._artist_inner.addWidget(self.artist_tracks_view)
        self._content_stack.addWidget(self._artist_inner)

        # [3] Cola (pista actual + siguientes en orden real/aleatorio)
        self.queue_model = QStandardItemModel(self)
        self.queue_view = self._make_track_list(self.queue_model)
        self._content_stack.addWidget(self.queue_view)

        self._main_stack.addWidget(self._content_stack)
        self.lyrics_view = LyricsView(self, store=self.store)
        self.lyrics_view._transparent_bg = True
        self.lyrics_view.setStyleSheet("background: transparent;")
        self._main_stack.addWidget(self.lyrics_view)
        root.addWidget(self._main_stack, 1)

        # ---- 3. BARRA INFERIOR DE FILTROS Y CARPETAS (ABAJO) ----
        bottom = QHBoxLayout()
        bottom.setSpacing(6)
        self._sub_group = QButtonGroup(self)
        self._sub_group.setExclusive(True)
        self.btn_sub_songs = QPushButton()
        self.btn_sub_albums = QPushButton()
        self.btn_sub_artists = QPushButton()
        bottom_btn_css = (
            "QPushButton{background:rgba(255,255,255,0.06);color:#f5f5f5;"
            "border:1px solid rgba(255,255,255,0.18);border-radius:8px;padding:6px 12px;}"
            "QPushButton:hover{background:rgba(255,255,255,0.14);}"
            f"QPushButton:checked{{background:rgba(255,255,255,0.16);border-color:{accent};}}"
        )
        for idx, b in enumerate((self.btn_sub_songs, self.btn_sub_albums, self.btn_sub_artists)):
            b.setCheckable(True)
            b.setStyleSheet(bottom_btn_css)
            self._sub_group.addButton(b, idx)
            bottom.addWidget(b)
        self.btn_sub_songs.setChecked(True)

        self.search_edit = QLineEdit()
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setMaximumWidth(260)
        self.search_edit.setStyleSheet(
            "QLineEdit{background:rgba(0,0,0,0.22);color:#f5f5f5;"
            "border:1px solid rgba(255,255,255,0.18);border-radius:8px;padding:5px 10px;}"
        )
        bottom.addWidget(self.search_edit)
        self.status = QLabel()
        self.status.setStyleSheet("background: transparent;")
        bottom.addWidget(self.status)
        bottom.addStretch(1)
        self.btn_folder = QPushButton()
        self.btn_files = QPushButton()
        self.btn_folder.setStyleSheet(bottom_btn_css)
        self.btn_files.setStyleSheet(bottom_btn_css)
        bottom.addWidget(self.btn_folder)
        bottom.addWidget(self.btn_files)
        root.addLayout(bottom)

        self._refresh_control_icons()

    def _make_track_list(self, model: QStandardItemModel) -> QListView:
        lv = QListView()
        lv.setModel(model)
        lv.setMouseTracking(True)
        lv.setUniformItemSizes(True)
        lv.setFrameShape(QListView.Shape.NoFrame)
        lv.setStyleSheet("QListView{background:transparent;border:none;outline:none;}")
        lv.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        lv.setItemDelegate(LibraryTrackDelegate(self._cover_cache, self._thumb_worker.request, lv))
        return lv

    def _make_card_grid(self, model: QStandardItemModel) -> QListView:
        gv = QListView()
        gv.setViewMode(QListView.ViewMode.IconMode)
        gv.setResizeMode(QListView.ResizeMode.Adjust)
        gv.setMovement(QListView.Movement.Static)
        gv.setSpacing(8)
        gv.setMouseTracking(True)
        gv.setUniformItemSizes(True)
        gv.setFrameShape(QListView.Shape.NoFrame)
        gv.setStyleSheet("QListView{background:transparent;border:none;outline:none;}")
        gv.setGridSize(QSize(AlbumGridDelegate.CARD_W, AlbumGridDelegate.CARD_H))
        gv.setModel(model)
        return gv

    def _connect_signals(self):
        self.btn_sub_songs.clicked.connect(lambda: self._show_library_tab(0))
        self.btn_sub_albums.clicked.connect(lambda: self._show_library_tab(1))
        self.btn_sub_artists.clicked.connect(lambda: self._show_library_tab(2))
        self.search_edit.textChanged.connect(self._apply_filter)

        self.btn_folder.clicked.connect(self._pick_folder)
        self.btn_files.clicked.connect(self._pick_files)

        self.songs_view.doubleClicked.connect(lambda idx: self._play_from_model(self.songs_model, idx.row()))
        self.album_tracks_view.doubleClicked.connect(lambda idx: self._play_from_model(self.album_tracks_model, idx.row()))
        self.artist_tracks_view.doubleClicked.connect(lambda idx: self._play_from_model(self.artist_tracks_model, idx.row()))
        self.queue_view.doubleClicked.connect(lambda idx: self._play_upcoming_row(idx.row()))

        for lv, m in (
            (self.songs_view, self.songs_model),
            (self.album_tracks_view, self.album_tracks_model),
            (self.artist_tracks_view, self.artist_tracks_model),
        ):
            lv.customContextMenuRequested.connect(lambda pos, v=lv, mod=m: self._track_context_menu(v, mod, pos))
        self.queue_view.customContextMenuRequested.connect(self._queue_track_menu)

        self.albums_grid.clicked.connect(self._open_album)
        self.albums_grid.doubleClicked.connect(self._play_album)
        self.artists_grid.clicked.connect(self._open_artist)
        self.artists_grid.doubleClicked.connect(self._play_artist)

        self._main_stack.currentChanged.connect(self._on_main_stack_changed)
        self.cover.clicked.connect(self.toggle_lyrics)
        self.btn_lyrics.clicked.connect(self.toggle_lyrics)
        self.btn_queue_jump.clicked.connect(self._toggle_queue_view)
        self.btn_mini.clicked.connect(self.toggle_mini_player)
        self.btn_fullscreen.clicked.connect(self.toggle_fullscreen_lyrics)

        self.btn_play.clicked.connect(self.toggle_play)
        self.btn_next.clicked.connect(self.next_track)
        self.btn_prev.clicked.connect(self.prev_track)
        self.btn_shuffle.clicked.connect(self.toggle_shuffle)
        self.btn_repeat.clicked.connect(self.cycle_repeat)
        self.volume.valueChanged.connect(self._on_volume_slider)
        self.seek.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.seek.sliderReleased.connect(self._seek_released)
        self.seek.sliderMoved.connect(lambda v: self.lbl_pos.setText(_fmt(v)))

        self.lyrics_view.seek_requested.connect(self.engine.seek)
        self.lyrics_view.close_requested.connect(self._exit_lyrics)

        self.engine.position_changed.connect(self._on_position)
        self.engine.duration_changed.connect(self._on_duration)
        self.engine.playing_changed.connect(self._on_playing)
        self.engine.track_finished.connect(self._on_track_finished)
        self.engine.error.connect(lambda m: self.status.setText(t("error", msg=m)))

    def retranslate(self):
        self.btn_sub_songs.setText(t("sub_songs"))
        self.btn_sub_albums.setText(t("sub_albums"))
        self.btn_sub_artists.setText(t("sub_artists"))
        self.search_edit.setPlaceholderText(t("search_ph"))
        self.btn_folder.setText(t("add_folder"))
        self.btn_files.setText(t("add_files"))
        self.hint.setText(t("empty"))
        self.btn_prev.setToolTip(t("prev"))
        self.btn_next.setToolTip(t("next"))
        self.btn_shuffle.setToolTip(t("shuffle"))
        self.btn_lyrics.setToolTip(t("lyrics_btn"))
        self.btn_queue_jump.setToolTip(t("queue_btn"))
        self.btn_mini.setToolTip(t("mini_btn"))
        self.btn_fullscreen.setToolTip(t("fullscreen_btn"))
        self.lyrics_view.retranslate()
        if self.queue.current is None:
            self.lbl_title.setText(t("nothing"))
        self._refresh_control_icons()

    def _refresh_control_icons(self):
        fg = theme_color("icon", "#e6e6e6")
        muted = theme_color("secondary", "#7f748c")
        accent = theme_color("accent", "#e879b9")
        accent_fg = theme_color("accent_foreground", "#141414")
        self.btn_play.setIcon(make_player_icon("pause" if self.engine.is_playing else "play", accent_fg, 18))
        self.btn_play.setToolTip(t("pause") if self.engine.is_playing else t("play"))
        self.btn_prev.setIcon(make_player_icon("prev", fg, 18))
        self.btn_next.setIcon(make_player_icon("next", fg, 18))

        shuf_on = self.queue.shuffle
        self.btn_shuffle.setIcon(
            make_player_icon("shuffle", accent if shuf_on else muted, 18, active=shuf_on)
        )
        self.btn_shuffle.setStyleSheet(
            "QPushButton{background:rgba(255,255,255,0.12);border:none;border-radius:16px;}"
            if shuf_on else
            "QPushButton{background:transparent;border:none;border-radius:16px;}QPushButton:hover{background:rgba(255,255,255,0.1);}"
        )

        rep_icon = "repeat_one" if self.queue.repeat_mode == "one" else "repeat"
        rep_on = self.queue.repeat_mode != "off"
        self.btn_repeat.setIcon(
            make_player_icon(rep_icon, accent if rep_on else muted, 18, active=rep_on)
        )
        self.btn_repeat.setToolTip(t(f"repeat_{self.queue.repeat_mode}"))
        self.btn_lyrics.setIcon(make_player_icon("lyrics", fg, 18))
        self.btn_queue_jump.setIcon(make_player_icon("queue", accent if self._showing_queue else fg, 18, active=self._showing_queue))
        self.btn_vol_icon.setIcon(make_player_icon("volume", fg, 18))
        self.btn_mini.setIcon(make_player_icon("mini", fg, 18))
        self.btn_fullscreen.setIcon(make_player_icon("fullscreen", fg, 18))
        if self._mini is not None:
            self._mini.set_state(
                self.engine.is_playing, self.queue.shuffle, self.queue.repeat_mode, self.volume.value()
            )

    # ---- navegación ----
    def _show_library_tab(self, idx: int):
        self._showing_queue = False
        self._main_stack.setCurrentIndex(0)
        self._emit_sidebar_tint()
        self.update()
        self._content_stack.setCurrentIndex(idx)
        if idx == 1:
            self._album_inner.setCurrentIndex(0)
        elif idx == 2:
            self._artist_inner.setCurrentIndex(0)
        self._refresh_control_icons()

    def _toggle_queue_view(self):
        self._main_stack.setCurrentIndex(0)
        self._emit_sidebar_tint()
        self.update()
        if self._showing_queue:
            checked = self._sub_group.checkedId()
            self._show_library_tab(checked if checked >= 0 else 0)
        else:
            self._showing_queue = True
            self._refresh_queue_view()
            self._content_stack.setCurrentIndex(3)
            self._refresh_control_icons()

    def _refresh_queue_view(self):
        self._populate_track_model(self.queue_model, self.queue.upcoming())

    # ---- carga y escaneo persistente ----
    def _load_persisted_library(self):
        tracks = self.store.all_tracks()
        self._set_library_tracks(tracks)
        self._restore_last_playback()
        for folder in self.store.folders():
            if os.path.isdir(folder):
                self._start_scan(folder, rescan=True)

    def _restore_last_playback(self):
        last_path = self.store.get("last_track_path", "")
        if not last_path:
            return
        q_paths = self.store.get("last_queue_paths", []) or []
        q_tracks = [self._tracks_by_path[_norm_path(p)] for p in q_paths if _norm_path(p) in self._tracks_by_path]
        if not q_tracks and _norm_path(last_path) in self._tracks_by_path:
            q_tracks = list(self._all_tracks)
        start_idx = -1
        norm_last = _norm_path(last_path)
        for i, trk in enumerate(q_tracks):
            if _norm_path(trk.path) == norm_last:
                start_idx = i
                break
        if start_idx < 0 or not os.path.isfile(q_tracks[start_idx].path):
            return
        self.queue.set_items(q_tracks, start=start_idx)
        self._pending_seek_ms = max(0, int(self.store.get("last_position_ms", 0) or 0))
        self._play_current(autoplay=False)

    def _set_library_tracks(self, tracks: List[TrackInfo]):
        self._all_tracks = sorted(
            tracks,
            key=lambda trk: (trk.artist.casefold(), trk.album.casefold(), trk.track_no, trk.title.casefold()),
        )
        self._tracks_by_path = {_norm_path(trk.path): trk for trk in self._all_tracks}
        self._apply_filter()

    def _apply_filter(self):
        filtered = filter_tracks(self._all_tracks, self.search_edit.text())
        self._populate_track_model(self.songs_model, filtered)
        self._albums = group_albums(filtered)
        self._populate_albums_grid(self._albums)
        self._artists = group_artists(filtered)
        self._populate_artists_grid(self._artists)
        self.hint.setVisible(len(self._all_tracks) == 0)
        self.songs_view.setVisible(len(self._all_tracks) > 0)
        self.status.setText(t("done", n=len(self._all_tracks)))

    def _populate_track_model(self, model: QStandardItemModel, tracks: List[TrackInfo]):
        model.clear()
        cur_path = _norm_path(self.queue.current.path) if self.queue.current else ""
        for trk in tracks:
            item = QStandardItem()
            item.setEditable(False)
            item.setData(trk, TRACK_ROLE)
            item.setData(bool(cur_path and _norm_path(trk.path) == cur_path), ACTIVE_ROLE)
            model.appendRow(item)

    def _populate_albums_grid(self, albums: List[Album]):
        self.albums_model.clear()
        for alb in albums:
            item = QStandardItem()
            item.setEditable(False)
            item.setData(alb, ALBUM_ROLE)
            self.albums_model.appendRow(item)

    def _populate_artists_grid(self, artists: List[Artist]):
        self.artists_model.clear()
        for art in artists:
            item = QStandardItem()
            item.setEditable(False)
            item.setData(art, ARTIST_ROLE)
            self.artists_model.appendRow(item)

    def _refresh_active_markers(self):
        cur_path = _norm_path(self.queue.current.path) if self.queue.current else ""
        for model in (self.songs_model, self.album_tracks_model, self.artist_tracks_model, self.queue_model):
            for row in range(model.rowCount()):
                it = model.item(row)
                trk = it.data(TRACK_ROLE)
                active = bool(cur_path and trk and _norm_path(trk.path) == cur_path)
                if bool(it.data(ACTIVE_ROLE)) != active:
                    it.setData(active, ACTIVE_ROLE)

    def _pick_folder(self):
        folder = QFileDialog.getExistingDirectory(self, t("pick_folder"))
        if folder:
            self.store.add_folder(folder)
            self._start_scan(folder)

    def _pick_files(self):
        exts = " ".join("*" + e for e in AUDIO_EXTENSIONS)
        files, _ = QFileDialog.getOpenFileNames(self, t("pick_files"), "", f"Audio ({exts})")
        if files:
            self._start_scan(files)

    def _start_scan(self, src, rescan: bool = False):
        known = self.store.known_mtimes(src) if isinstance(src, str) else {}
        worker = _ScanWorker(src, known)
        self._workers.append(worker)
        folder = src if isinstance(src, str) else ""
        worker.batch.connect(lambda b, f=folder: self._on_scan_batch(f, b), Qt.ConnectionType.QueuedConnection)
        worker.finished.connect(lambda f, rem, w=worker: self._on_scan_done(w, f, rem), Qt.ConnectionType.QueuedConnection)
        if not rescan:
            self.status.setText(t("scanning", n=len(self._all_tracks)))
        threading.Thread(target=worker.run, daemon=True).start()

    def _on_scan_batch(self, folder: str, tracks: List[TrackInfo]):
        self.store.upsert_tracks(tracks, folder)
        for trk in tracks:
            self._tracks_by_path[_norm_path(trk.path)] = trk
        self._set_library_tracks(list(self._tracks_by_path.values()))

    def _on_scan_done(self, worker: _ScanWorker, folder: str, removed: List[str]):
        if worker in self._workers:
            self._workers.remove(worker)
        if removed:
            self.store.delete_tracks(removed)
            for p in removed:
                self._tracks_by_path.pop(_norm_path(p), None)
            self._set_library_tracks(list(self._tracks_by_path.values()))
        else:
            self.status.setText(t("done", n=len(self._all_tracks)))

    def _on_thumb_ready(self, key: str):
        self._cover_cache.invalidate(key)
        for v in (
            self.songs_view, self.albums_grid, self.album_tracks_view,
            self.artists_grid, self.artist_tracks_view, self.queue_view,
        ):
            v.viewport().update()

    # ---- álbumes y artistas ----
    def _open_album(self, index: QModelIndex):
        alb = index.data(ALBUM_ROLE)
        if alb is None:
            return
        self._populate_track_model(self.album_tracks_model, alb.tracks)
        self._album_inner.setCurrentIndex(1)

    def _play_album(self, index: QModelIndex):
        alb = index.data(ALBUM_ROLE)
        if alb and alb.tracks:
            self.queue.set_items(alb.tracks, start=0)
            self._play_current()

    def _open_artist(self, index: QModelIndex):
        art = index.data(ARTIST_ROLE)
        if art is None:
            return
        self._populate_track_model(self.artist_tracks_model, art.tracks)
        self._artist_inner.setCurrentIndex(1)

    def _play_artist(self, index: QModelIndex):
        art = index.data(ARTIST_ROLE)
        if art and art.tracks:
            self.queue.set_items(art.tracks, start=0)
            self._play_current()

    # ---- menús contextuales ----
    def _track_context_menu(self, view: QListView, model: QStandardItemModel, pos):
        idx = view.indexAt(pos)
        if not idx.isValid():
            return
        trk: TrackInfo = idx.data(TRACK_ROLE)
        menu = QMenu(self)
        act_play = menu.addAction(t("play_now"))
        act_q = menu.addAction(t("add_to_queue"))
        chosen = menu.exec(view.viewport().mapToGlobal(pos))
        if chosen == act_play:
            self._play_from_model(model, idx.row())
        elif chosen == act_q:
            self.queue.append(trk)
            if self._showing_queue:
                self._refresh_queue_view()

    def _queue_track_menu(self, pos):
        idx = self.queue_view.indexAt(pos)
        if not idx.isValid():
            return
        trk: TrackInfo = idx.data(TRACK_ROLE)
        menu = QMenu(self)
        act_play = menu.addAction(t("play_now"))
        act_rem = menu.addAction(t("remove_from_list"))
        chosen = menu.exec(self.queue_view.viewport().mapToGlobal(pos))
        if chosen == act_play:
            self._play_upcoming_row(idx.row())
        elif chosen == act_rem:
            for i, item in enumerate(self.queue.items):
                if item is trk:
                    self.queue.remove_at(i)
                    break
            self._refresh_queue_view()

    # ---- reproducción ----
    def _model_tracks(self, model: QStandardItemModel) -> List[TrackInfo]:
        return [model.item(r).data(TRACK_ROLE) for r in range(model.rowCount())]

    def _play_from_model(self, model: QStandardItemModel, row: int):
        tracks = self._model_tracks(model)
        if not tracks or not (0 <= row < len(tracks)):
            return
        self.queue.set_items(tracks, start=row)
        self._play_current()

    def _play_upcoming_row(self, upcoming_row: int):
        upcoming = self.queue.upcoming()
        if not (0 <= upcoming_row < len(upcoming)):
            return
        target = upcoming[upcoming_row]
        for i, item in enumerate(self.queue.items):
            if item is target:
                self.queue.jump(i)
                self._play_current()
                return

    def _play_current(self, autoplay: bool = True):
        track = self.queue.current
        if track is None:
            return
        self.engine.load(track.path, autoplay=autoplay)
        self.store.set("last_track_path", track.path)
        self.store.set("last_queue_paths", [t_.path for t_ in self.queue.items])
        if autoplay:
            self._pending_seek_ms = 0
            self.store.set("last_position_ms", 0)
        info = read_track(track.path, with_cover=True)
        self._current_cover_bytes = info.cover
        self._dominant_color = dominant_color_from_bytes(info.cover) if info.cover else None
        self.lbl_title.setText(info.title)
        self.lbl_artist.setText(" · ".join(x for x in (info.artist, info.album) if x))
        self._set_bar_cover(info.cover)
        self.lyrics_view.set_track(track.path, info.title, info.artist, info.cover, info.duration_s)
        self._emit_sidebar_tint()
        self.update()
        if self._mini is not None:
            self._mini.set_track(info.title, info.artist, info.cover)
            self._mini.set_lyrics_doc(self.lyrics_view._doc)
        self._refresh_queue_view()
        self._refresh_active_markers()
        self.track_changed.emit(info, info.cover)

    def _set_bar_cover(self, cover_bytes: Optional[bytes]):
        px = self._cover_px
        pix = QPixmap()
        if cover_bytes and pix.loadFromData(cover_bytes):
            scaled = pix.scaled(px, px, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            out = QPixmap(px, px)
            out.fill(Qt.GlobalColor.transparent)
            p = QPainter(out)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            path = QPainterPath()
            radius = 6 if px <= 60 else 12
            path.addRoundedRect(0, 0, px, px, radius, radius)
            p.setClipPath(path)
            p.drawPixmap(0, 0, scaled)
            p.end()
            self.cover.setIcon(out)
        else:
            self.cover.setIcon(make_player_icon("nav", theme_color("icon", "#e6e6e6"), px // 2))

    def _apply_player_layout(self, lyrics: bool):
        """Modo letra: portada grande centrada, debajo título, artista-álbum y controles."""
        if lyrics == self._lyrics_layout_active:
            return
        self._lyrics_layout_active = lyrics
        bar, lv = self._bar_h, self._bar_lv
        widgets = (self.cover, self._meta_widget, self._center_widget, self._right_widget)
        for w in widgets:
            (lv if not lyrics else bar).removeWidget(w)

        center_al = Qt.AlignmentFlag.AlignHCenter
        if lyrics:
            self._cover_px = 150
            self.cover.setFixedSize(150, 150)
            self.cover.setIconSize(QSize(150, 150))
            self.cover.setStyleSheet("QPushButton{border:none;border-radius:12px;background:rgba(255,255,255,0.06);padding:0;}")
            self.lbl_title.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
            self.lbl_artist.setFont(QFont("Segoe UI", 10))
            self.lbl_title.setAlignment(center_al)
            self.lbl_artist.setAlignment(center_al)
            lv.addWidget(self.cover, 0, center_al)
            lv.addWidget(self._meta_widget)
            lv.addWidget(self._center_widget)
            lv.addWidget(self._right_widget, 0, center_al)
            self.seek.setMinimumWidth(420)
            self.seek.setMaximumWidth(560)
            self._seek_row.setStretch(0, 1)
            self._seek_row.setStretch(2, 0)
            self._seek_row.setStretch(4, 1)
        else:
            self._cover_px = 52
            self.cover.setFixedSize(52, 52)
            self.cover.setIconSize(QSize(52, 52))
            self.cover.setStyleSheet("QPushButton{border:none;border-radius:6px;background:rgba(255,255,255,0.06);padding:0;}")
            self.lbl_title.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            self.lbl_artist.setFont(QFont("Segoe UI", 8))
            self.lbl_title.setAlignment(Qt.AlignmentFlag.AlignLeft)
            self.lbl_artist.setAlignment(Qt.AlignmentFlag.AlignLeft)
            bar.addWidget(self.cover)
            bar.addWidget(self._meta_widget, 1)
            bar.addWidget(self._center_widget, 2)
            bar.addWidget(self._right_widget, 1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.seek.setMinimumWidth(240)
            self.seek.setMaximumWidth(16777215)
            self._seek_row.setStretch(0, 0)
            self._seek_row.setStretch(2, 1)
            self._seek_row.setStretch(4, 0)

        self._bar_normal.setVisible(not lyrics)
        self._bar_lyrics.setVisible(lyrics)
        self._set_bar_cover(self._current_cover_bytes)

    def _on_main_stack_changed(self, idx: int):
        self._apply_player_layout(idx == 1)
        self._emit_sidebar_tint()
        self.update()

    def toggle_play(self):
        if self.queue.current is None and self.songs_model.rowCount():
            self._play_from_model(self.songs_model, 0)
        else:
            self.engine.toggle()

    def next_track(self):
        if self.queue.next(auto=False) is not None:
            self._play_current()
        else:
            self.engine.stop()

    def _on_track_finished(self):
        if self.queue.next(auto=True) is not None:
            self._play_current()
        else:
            self.engine.stop()

    def prev_track(self):
        if self.engine.position_ms() > 3000:
            self.engine.seek(0)
        elif self.queue.previous() is not None:
            self._play_current()

    def toggle_shuffle(self):
        self.queue.set_shuffle(not self.queue.shuffle)
        self.store.set("shuffle", self.queue.shuffle)
        self._refresh_queue_view()
        self._refresh_control_icons()

    def cycle_repeat(self):
        mode = self.queue.cycle_repeat()
        self.store.set("repeat_mode", mode)
        self._refresh_control_icons()

    def _on_volume_slider(self, value: int):
        self.engine.set_volume(value / 100.0)
        self.store.set("volume", int(value))
        if self._mini is not None:
            self._mini.set_state(self.engine.is_playing, self.queue.shuffle, self.queue.repeat_mode, value)

    def clear_queue(self):
        self.engine.release()
        self.queue.clear()
        self._current_cover_bytes = None
        self._dominant_color = None
        self._emit_sidebar_tint()
        self.update()
        self.lbl_title.setText(t("nothing"))
        self.lbl_artist.clear()
        self._set_bar_cover(None)
        self._refresh_queue_view()
        self._refresh_active_markers()
        self.track_changed.emit(None, None)

    def clear(self):
        self.clear_queue()

    def current_track(self) -> Optional[TrackInfo]:
        return self.queue.current

    def current_notification_cover(self) -> Optional[str]:
        cur = self.queue.current
        if cur is None:
            return None
        return ensure_notification_cover(cur.cover_key, self._current_cover_bytes)

    # ---- vistas especiales (letras, mini-player, pantalla completa) ----
    def _emit_sidebar_tint(self):
        in_lyrics = self._main_stack.currentIndex() == 1
        self.sidebar_tint_changed.emit(self._dominant_color if in_lyrics else None)

    def _exit_lyrics(self):
        self._main_stack.setCurrentIndex(0)
        self._emit_sidebar_tint()
        self.update()

    def toggle_lyrics(self):
        self._main_stack.setCurrentIndex(0 if self._main_stack.currentIndex() == 1 else 1)
        self._emit_sidebar_tint()
        self.update()

    def toggle_fullscreen_lyrics(self):
        win = self.window()
        if win is None:
            return
        if win.isFullScreen():
            win.showNormal()
        else:
            self._main_stack.setCurrentIndex(1)
            self._emit_sidebar_tint()
            self.update()
            win.showFullScreen()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        app_bg = QColor(theme_color("background", "#1a111c"))
        p.fillRect(self.rect(), app_bg)

        dom = self._dominant_color
        if dom is None:
            return

        w, h = max(1, self.width()), max(1, self.height())
        if self._main_stack.currentIndex() == 1:
            # Vista de letras: todo el contenedor toma el color con desvanecimiento hacia los bordes
            p.fillRect(self.rect(), dom)
            vig = QRadialGradient(w * 0.5, h * 0.45, max(w, h) * 0.72)
            vig.setColorAt(0.0, QColor(0, 0, 0, 0))
            vig.setColorAt(0.7, QColor(dom.darker(135).red(), dom.darker(135).green(), dom.darker(135).blue(), 90))
            vig.setColorAt(1.0, QColor(app_bg.red(), app_bg.green(), app_bg.blue(), 190))
            p.fillRect(self.rect(), vig)
        else:
            # Reproduciendo sin letras: el desvanecimiento termina justo donde inicia la lista de canciones
            fade_end = max(90, self._main_stack.y() + 28)
            vert = QLinearGradient(0, 0, 0, fade_end)
            vert.setColorAt(0.0, QColor(dom.red(), dom.green(), dom.blue(), 235))
            vert.setColorAt(0.65, QColor(dom.red(), dom.green(), dom.blue(), 150))
            vert.setColorAt(1.0, QColor(dom.red(), dom.green(), dom.blue(), 0))
            p.fillRect(0, 0, w, fade_end, vert)

    def toggle_mini_player(self):
        if self._mini is None:
            self._mini = MiniPlayerWindow()
            self._mini.play_pause_clicked.connect(self.toggle_play)
            self._mini.prev_clicked.connect(self.prev_track)
            self._mini.next_clicked.connect(self.next_track)
            self._mini.shuffle_clicked.connect(self.toggle_shuffle)
            self._mini.repeat_clicked.connect(self.cycle_repeat)
            self._mini.seek_requested.connect(self.engine.seek)
            self._mini.volume_changed.connect(self.volume.setValue)
            self._mini.restore_requested.connect(self._restore_from_mini)
            self._mini.geometry_changed.connect(self._save_mini_geometry)

        if self._mini.isVisible():
            self._restore_from_mini()
            return
        cur = self.queue.current
        self._mini.set_track(
            cur.title if cur else t("nothing"),
            cur.artist if cur else "",
            self._current_cover_bytes,
        )
        self._mini.set_lyrics_doc(self.lyrics_view._doc)
        self._mini.set_state(
            self.engine.is_playing, self.queue.shuffle, self.queue.repeat_mode, self.volume.value()
        )
        self._mini.set_position(self.engine.position_ms(), self.engine.duration_ms())
        self._mini.update_lyrics(self.engine.position_ms() + self.lyrics_view._live_offset_ms)
        self._place_mini_player()
        self._mini.show()
        self._mini.raise_()
        win = self.window()
        if win is not None and win is not self:
            win.hide()

    def _save_mini_geometry(self, x: int, y: int, w: int, h: int):
        self.store.set("mini_geometry", [int(x), int(y), int(w), int(h)])

    def _place_mini_player(self):
        from PySide6.QtWidgets import QApplication

        saved = self.store.get("mini_geometry")
        if isinstance(saved, list) and len(saved) == 4:
            x, y, w, h = [int(v) for v in saved]
            w = max(self._mini.minimumWidth(), w)
            h = max(self._mini.minimumHeight(), h)
            screen = QApplication.primaryScreen()
            for scr in QApplication.screens():
                if scr.availableGeometry().contains(x + w // 2, y + h // 2):
                    screen = scr
                    break
            if screen is not None:
                avail = screen.availableGeometry()
                x = max(avail.left(), min(x, avail.right() - w))
                y = max(avail.top(), min(y, avail.bottom() - h))
            self._mini.setGeometry(x, y, w, h)
            return

        win = self.window()
        w, h = self._mini.width(), self._mini.height()
        if win is not None and win is not self:
            wg = win.geometry()
            x = wg.right() - w - 16
            y = wg.bottom() - h - 16
        else:
            avail = QApplication.primaryScreen().availableGeometry()
            x = avail.right() - w - 20
            y = avail.bottom() - h - 20
        self._mini.move(max(0, x), max(0, y))

    def _restore_from_mini(self):
        if self._mini is not None:
            self._mini.hide()
        win = self.window()
        if win is not None and win is not self:
            win.showNormal()
            win.raise_()
            win.activateWindow()

    # ---- UI <- engine ----
    def _on_position(self, ms: int):
        if not self._seeking:
            self.seek.setValue(ms)
            self.lbl_pos.setText(_fmt(ms))
        self.lyrics_view.update_position(ms)
        if self._mini is not None and self._mini.isVisible():
            self._mini.set_position(ms, self.engine.duration_ms())
            self._mini.update_lyrics(ms + self.lyrics_view._live_offset_ms)
        sec = int(ms // 5000)
        if self.queue.current is not None and sec != self._last_saved_pos_s:
            self._last_saved_pos_s = sec
            self.store.set("last_position_ms", int(ms))

    def _on_duration(self, ms: int):
        self.seek.setRange(0, ms)
        self.lbl_dur.setText(_fmt(ms))
        if self._pending_seek_ms > 0 and ms > 0:
            target = min(self._pending_seek_ms, max(0, ms - 500))
            self._pending_seek_ms = 0
            self.engine.seek(target)
            self.seek.setValue(target)
            self.lbl_pos.setText(_fmt(target))

    def _on_playing(self, playing: bool):
        self._refresh_control_icons()
        self.playing_changed.emit(playing)

    def _seek_released(self):
        self._seeking = False
        pos = self.seek.value()
        self.engine.seek(pos)
        self.seeked.emit(pos)

    # ---- drag & drop ----
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        files = []
        for url in e.mimeData().urls():
            p = url.toLocalFile()
            if os.path.isdir(p):
                self.store.add_folder(p)
                self._start_scan(p)
            elif p and p.lower().endswith((".lrc", ".txt")):
                self.lyrics_view.load_lrc_file(p)
                self._main_stack.setCurrentIndex(1)
            elif p and is_audio_file(p):
                files.append(p)
        if files:
            self._start_scan(files)

    def add_paths(self, paths: List[str]):
        files = [p for p in paths if is_audio_file(p)]
        if files:
            self._start_scan(files)

    def shutdown(self):
        if self.queue.current is not None:
            self.store.set("last_position_ms", int(self.engine.position_ms()))
        for w in list(self._workers):
            w.cancel()
        self._thumb_worker.stop()
        if self._mini is not None:
            self._mini.close()
        self.engine.release()
