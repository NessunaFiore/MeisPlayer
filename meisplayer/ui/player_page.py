"""Página 'Reproductor' (F1 + UI biblioteca/playlists/letras/mini-player)."""

import os
import threading
from typing import Dict, List, Optional

from PySide6.QtCore import QModelIndex, QObject, QSize, Qt, Signal
from PySide6.QtGui import QAction, QPainter, QPainterPath, QPixmap, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QSlider,
    QSplitter,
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
    TRACK_ROLE,
    AlbumGridDelegate,
    CoverPixmapCache,
    LibraryTrackDelegate,
)
from meisplayer.ui.icons import make_player_icon, theme_color
from meisplayer.ui.lyrics_view import LyricsView
from meisplayer.ui.mini_player import MiniPlayerWindow
from meisplayer.ui.strings import t


def _fmt(ms: float) -> str:
    s = int(max(0, ms) // 1000)
    return f"{s // 60}:{s % 60:02d}"


def _norm_path(p: str) -> str:
    return os.path.normpath(p)


class _ScanWorker(QObject):
    batch = Signal(list)
    finished = Signal(str, list)  # folder, removed_paths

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
                info = read_track(np)
                batch.append(info)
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
    ready = Signal(str)  # cover_key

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
    track_changed = Signal(object, object)  # TrackInfo|None, cover_bytes|None
    playing_changed = Signal(bool)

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
        self._selected_album: Optional[Album] = None
        self._selected_artist: Optional[Artist] = None
        self._current_cover_bytes: Optional[bytes] = None
        self._seeking = False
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

    # ---- persistencia de ajustes ----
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

    # ---- UI ----
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 12)
        root.setSpacing(10)

        self._main_stack = QStackedWidget()
        browser = QWidget()
        bl = QVBoxLayout(browser)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(10)

        # Barra superior: pestañas principales + acciones
        top = QHBoxLayout()
        top.setSpacing(6)
        self._tab_group = QButtonGroup(self)
        self._tab_group.setExclusive(True)
        self.btn_tab_library = QPushButton()
        self.btn_tab_playlists = QPushButton()
        self.btn_tab_queue = QPushButton()
        for idx, b in enumerate((self.btn_tab_library, self.btn_tab_playlists, self.btn_tab_queue)):
            b.setCheckable(True)
            self._tab_group.addButton(b, idx)
            top.addWidget(b)
        self.btn_tab_library.setChecked(True)

        top.addStretch(1)
        self.btn_folder = QPushButton()
        self.btn_files = QPushButton()
        self.btn_folders_mgr = QPushButton()
        self.btn_new_pl = QPushButton()
        for b in (self.btn_folder, self.btn_files, self.btn_folders_mgr, self.btn_new_pl):
            top.addWidget(b)
        bl.addLayout(top)

        # Sub-barra de biblioteca: Canciones / Álbumes / Artistas + buscador + estado
        self._sub_bar = QWidget()
        sub = QHBoxLayout(self._sub_bar)
        sub.setContentsMargins(0, 0, 0, 0)
        sub.setSpacing(6)
        self._sub_group = QButtonGroup(self)
        self._sub_group.setExclusive(True)
        self.btn_sub_songs = QPushButton()
        self.btn_sub_albums = QPushButton()
        self.btn_sub_artists = QPushButton()
        for idx, b in enumerate((self.btn_sub_songs, self.btn_sub_albums, self.btn_sub_artists)):
            b.setCheckable(True)
            self._sub_group.addButton(b, idx)
            sub.addWidget(b)
        self.btn_sub_songs.setChecked(True)

        self.search_edit = QLineEdit()
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setMaximumWidth(280)
        sub.addStretch(1)
        sub.addWidget(self.search_edit)
        self.status = QLabel()
        sub.addWidget(self.status)
        bl.addWidget(self._sub_bar)

        # Contenido central: [0: Biblioteca] [1: Playlists] [2: Cola]
        self._content_stack = QStackedWidget()

        # --- Página Biblioteca (0: Canciones, 1: Álbumes, 2: Artistas) ---
        self._lib_stack = QStackedWidget()

        # Canciones
        songs_wrap = QWidget()
        swl = QVBoxLayout(songs_wrap)
        swl.setContentsMargins(0, 0, 0, 0)
        self.songs_model = QStandardItemModel(self)
        self.songs_view = self._make_track_list(self.songs_model)
        self.hint = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.hint.setWordWrap(True)
        swl.addWidget(self.songs_view, 1)
        swl.addWidget(self.hint)
        self._lib_stack.addWidget(songs_wrap)

        # Álbumes
        albums_wrap = QWidget()
        awl = QVBoxLayout(albums_wrap)
        awl.setContentsMargins(0, 0, 0, 0)
        awl.setSpacing(6)
        self._album_header = QWidget()
        ahl = QHBoxLayout(self._album_header)
        ahl.setContentsMargins(0, 0, 0, 0)
        self.btn_all_albums = QPushButton()
        self.lbl_album_title = QLabel()
        self.lbl_album_title.setStyleSheet("font-weight: bold; font-size: 14px;")
        ahl.addWidget(self.btn_all_albums)
        ahl.addWidget(self.lbl_album_title, 1)
        self._album_header.setVisible(False)
        awl.addWidget(self._album_header)

        self._album_inner = QStackedWidget()
        self.albums_model = QStandardItemModel(self)
        self.albums_grid = QListView()
        self.albums_grid.setViewMode(QListView.ViewMode.IconMode)
        self.albums_grid.setResizeMode(QListView.ResizeMode.Adjust)
        self.albums_grid.setMovement(QListView.Movement.Static)
        self.albums_grid.setSpacing(8)
        self.albums_grid.setMouseTracking(True)
        self.albums_grid.setUniformItemSizes(True)
        self.albums_grid.setGridSize(QSize(AlbumGridDelegate.CARD_W, AlbumGridDelegate.CARD_H))
        self.albums_grid.setModel(self.albums_model)
        self.albums_grid.setItemDelegate(
            AlbumGridDelegate(self._cover_cache, self._thumb_worker.request, self.albums_grid)
        )
        self.album_tracks_model = QStandardItemModel(self)
        self.album_tracks_view = self._make_track_list(self.album_tracks_model)
        self._album_inner.addWidget(self.albums_grid)
        self._album_inner.addWidget(self.album_tracks_view)
        awl.addWidget(self._album_inner, 1)
        self._lib_stack.addWidget(albums_wrap)

        # Artistas
        art_split = QSplitter(Qt.Orientation.Horizontal)
        self.artists_list = QListWidget()
        self.artists_list.setMaximumWidth(260)
        self.artist_tracks_model = QStandardItemModel(self)
        self.artist_tracks_view = self._make_track_list(self.artist_tracks_model)
        art_split.addWidget(self.artists_list)
        art_split.addWidget(self.artist_tracks_view)
        art_split.setStretchFactor(1, 1)
        self._lib_stack.addWidget(art_split)

        self._content_stack.addWidget(self._lib_stack)

        # --- Página Playlists ---
        pl_split = QSplitter(Qt.Orientation.Horizontal)
        pl_left = QWidget()
        pll = QVBoxLayout(pl_left)
        pll.setContentsMargins(0, 0, 0, 0)
        self.playlists_list = QListWidget()
        pl_btns = QHBoxLayout()
        self.btn_pl_rename = QPushButton()
        self.btn_pl_delete = QPushButton()
        pl_btns.addWidget(self.btn_pl_rename)
        pl_btns.addWidget(self.btn_pl_delete)
        pll.addWidget(self.playlists_list, 1)
        pll.addLayout(pl_btns)
        pl_left.setMaximumWidth(260)

        self.pl_tracks_model = QStandardItemModel(self)
        self.pl_tracks_view = self._make_track_list(self.pl_tracks_model)
        pl_split.addWidget(pl_left)
        pl_split.addWidget(self.pl_tracks_view)
        pl_split.setStretchFactor(1, 1)
        self._content_stack.addWidget(pl_split)

        # --- Página Cola ---
        queue_wrap = QWidget()
        qwl = QVBoxLayout(queue_wrap)
        qwl.setContentsMargins(0, 0, 0, 0)
        q_top = QHBoxLayout()
        self.btn_clear_queue = QPushButton()
        q_top.addStretch(1)
        q_top.addWidget(self.btn_clear_queue)
        qwl.addLayout(q_top)
        self.queue_model = QStandardItemModel(self)
        self.queue_view = self._make_track_list(self.queue_model)
        qwl.addWidget(self.queue_view, 1)
        self._content_stack.addWidget(queue_wrap)

        bl.addWidget(self._content_stack, 1)
        self._main_stack.addWidget(browser)

        # Vista de letras
        self.lyrics_view = LyricsView(self, store=self.store)
        self._main_stack.addWidget(self.lyrics_view)
        root.addWidget(self._main_stack, 1)

        # Barra inferior del reproductor (inspirada en captura 1)
        bar_wrap = QWidget()
        bar_wrap.setObjectName("playerBar")
        bwl = QVBoxLayout(bar_wrap)
        bwl.setContentsMargins(6, 6, 6, 2)
        bwl.setSpacing(6)

        bar = QHBoxLayout()
        bar.setSpacing(12)

        # Izquierda: portada + título/artista
        self.cover = QPushButton()
        self.cover.setFixedSize(52, 52)
        self.cover.setIconSize(QSize(52, 52))
        self.cover.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cover.setStyleSheet("QPushButton{border:none;border-radius:6px;background:rgba(255,255,255,0.06);padding:0;}")
        bar.addWidget(self.cover)

        meta = QVBoxLayout()
        meta.setSpacing(1)
        self.lbl_title = QLabel()
        self.lbl_title.setStyleSheet("font-weight: bold; font-size: 13px;")
        self.lbl_artist = QLabel()
        self.lbl_artist.setStyleSheet(f"color: {theme_color('secondary', '#b0a4bd')}; font-size: 11px;")
        meta.addWidget(self.lbl_title)
        meta.addWidget(self.lbl_artist)
        bar.addLayout(meta, 1)

        # Centro: shuffle, prev, play, next, repeat + barra de progreso
        center = QVBoxLayout()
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
        self.lbl_dur = QLabel("0:00")
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        self.seek.setMinimumWidth(240)
        seek_row.addWidget(self.lbl_pos)
        seek_row.addWidget(self.seek, 1)
        seek_row.addWidget(self.lbl_dur)
        center.addLayout(seek_row)
        bar.addLayout(center, 2)

        # Derecha: letras, cola, volumen, mini-player, pantalla completa
        right = QHBoxLayout()
        right.setSpacing(4)
        right.addStretch(1)
        self.btn_lyrics = QPushButton()
        self.btn_queue_jump = QPushButton()
        self.btn_vol_icon = QPushButton()
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(int(self.engine.volume() * 100))
        self.volume.setFixedWidth(90)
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
        bar.addLayout(right, 1)

        bwl.addLayout(bar)
        root.addWidget(bar_wrap)
        self._refresh_control_icons()

    def _make_track_list(self, model: QStandardItemModel) -> QListView:
        lv = QListView()
        lv.setModel(model)
        lv.setMouseTracking(True)
        lv.setUniformItemSizes(True)
        lv.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        lv.setItemDelegate(LibraryTrackDelegate(self._cover_cache, self._thumb_worker.request, lv))
        return lv

    # ---- señales ----
    def _connect_signals(self):
        self._tab_group.idClicked.connect(self._on_main_tab)
        self._sub_group.idClicked.connect(self._on_sub_tab)
        self.search_edit.textChanged.connect(self._apply_filter)

        self.btn_folder.clicked.connect(self._pick_folder)
        self.btn_files.clicked.connect(self._pick_files)
        self.btn_folders_mgr.clicked.connect(self._manage_folders)
        self.btn_new_pl.clicked.connect(self._new_playlist)
        self.btn_pl_rename.clicked.connect(self._rename_playlist)
        self.btn_pl_delete.clicked.connect(self._delete_playlist)
        self.btn_clear_queue.clicked.connect(self.clear_queue)
        self.btn_all_albums.clicked.connect(self._show_albums_grid)

        self.songs_view.doubleClicked.connect(lambda idx: self._play_from_model(self.songs_model, idx.row()))
        self.album_tracks_view.doubleClicked.connect(lambda idx: self._play_from_model(self.album_tracks_model, idx.row()))
        self.artist_tracks_view.doubleClicked.connect(lambda idx: self._play_from_model(self.artist_tracks_model, idx.row()))
        self.pl_tracks_view.doubleClicked.connect(lambda idx: self._play_from_model(self.pl_tracks_model, idx.row()))
        self.queue_view.doubleClicked.connect(lambda idx: self._play_row(idx.row()))

        for lv, m in (
            (self.songs_view, self.songs_model),
            (self.album_tracks_view, self.album_tracks_model),
            (self.artist_tracks_view, self.artist_tracks_model),
        ):
            lv.customContextMenuRequested.connect(lambda pos, v=lv, mod=m: self._track_context_menu(v, mod, pos))
        self.pl_tracks_view.customContextMenuRequested.connect(self._playlist_track_menu)
        self.queue_view.customContextMenuRequested.connect(self._queue_track_menu)

        self.albums_grid.clicked.connect(self._open_album)
        self.albums_grid.doubleClicked.connect(self._play_album)
        self.artists_list.currentRowChanged.connect(self._open_artist_row)
        self.playlists_list.currentRowChanged.connect(self._open_playlist_row)

        self.cover.clicked.connect(self.toggle_lyrics)
        self.btn_lyrics.clicked.connect(self.toggle_lyrics)
        self.btn_queue_jump.clicked.connect(lambda: self._select_main_tab(2))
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
        self.lyrics_view.close_requested.connect(lambda: self._main_stack.setCurrentIndex(0))

        self.engine.position_changed.connect(self._on_position)
        self.engine.duration_changed.connect(self._on_duration)
        self.engine.playing_changed.connect(self._on_playing)
        self.engine.track_finished.connect(self._on_track_finished)
        self.engine.error.connect(lambda m: self.status.setText(t("error", msg=m)))

    # ---- textos ----
    def retranslate(self):
        self.btn_tab_library.setText(t("tab_library"))
        self.btn_tab_playlists.setText(t("tab_playlists"))
        self.btn_tab_queue.setText(t("tab_queue"))
        self.btn_sub_songs.setText(t("sub_songs"))
        self.btn_sub_albums.setText(t("sub_albums"))
        self.btn_sub_artists.setText(t("sub_artists"))
        self.search_edit.setPlaceholderText(t("search_ph"))
        self.btn_folder.setText(t("add_folder"))
        self.btn_files.setText(t("add_files"))
        self.btn_folders_mgr.setText(t("folders_btn"))
        self.btn_new_pl.setText(t("new_playlist"))
        self.btn_pl_rename.setText(t("rename_playlist"))
        self.btn_pl_delete.setText(t("delete_playlist"))
        self.btn_clear_queue.setText(t("clear"))
        self.btn_all_albums.setText("← " + t("all_albums"))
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
        accent = theme_color("accent", "#e879b9")
        accent_fg = theme_color("accent_foreground", "#141414")
        self.btn_play.setIcon(make_player_icon("pause" if self.engine.is_playing else "play", accent_fg, 18))
        self.btn_play.setToolTip(t("pause") if self.engine.is_playing else t("play"))
        self.btn_prev.setIcon(make_player_icon("prev", fg, 18))
        self.btn_next.setIcon(make_player_icon("next", fg, 18))
        self.btn_shuffle.setIcon(make_player_icon("shuffle", accent if self.queue.shuffle else fg, 18))
        rep_icon = "repeat_one" if self.queue.repeat_mode == "one" else "repeat"
        rep_col = accent if self.queue.repeat_mode != "off" else fg
        self.btn_repeat.setIcon(make_player_icon(rep_icon, rep_col, 18))
        self.btn_repeat.setToolTip(t(f"repeat_{self.queue.repeat_mode}"))
        self.btn_lyrics.setIcon(make_player_icon("lyrics", fg, 18))
        self.btn_queue_jump.setIcon(make_player_icon("queue", fg, 18))
        self.btn_vol_icon.setIcon(make_player_icon("volume", fg, 18))
        self.btn_mini.setIcon(make_player_icon("mini", fg, 18))
        self.btn_fullscreen.setIcon(make_player_icon("fullscreen", fg, 18))
        if self._mini is not None:
            self._mini.set_state(
                self.engine.is_playing, self.queue.shuffle, self.queue.repeat_mode, self.volume.value()
            )

    # ---- navegación interna ----
    def _select_main_tab(self, idx: int):
        btn = self._tab_group.button(idx)
        if btn:
            btn.setChecked(True)
        self._on_main_tab(idx)

    def _on_main_tab(self, idx: int):
        self._main_stack.setCurrentIndex(0)
        self._content_stack.setCurrentIndex(idx)
        self._sub_bar.setVisible(idx == 0)
        if idx == 1:
            self._refresh_playlists()
        elif idx == 2:
            self._populate_track_model(self.queue_model, self.queue.items)

    def _on_sub_tab(self, idx: int):
        self._lib_stack.setCurrentIndex(idx)
        if idx == 1:
            self._show_albums_grid()

    # ---- carga y escaneo persistente ----
    def _load_persisted_library(self):
        tracks = self.store.all_tracks()
        self._set_library_tracks(tracks)
        self._refresh_playlists()
        for folder in self.store.folders():
            if os.path.isdir(folder):
                self._start_scan(folder, rescan=True)

    def _set_library_tracks(self, tracks: List[TrackInfo]):
        self._all_tracks = sorted(tracks, key=lambda trk: (trk.artist.casefold(), trk.album.casefold(), trk.track_no, trk.title.casefold()))
        self._tracks_by_path = {_norm_path(trk.path): trk for trk in self._all_tracks}
        self._apply_filter()

    def _apply_filter(self):
        filtered = filter_tracks(self._all_tracks, self.search_edit.text())
        self._populate_track_model(self.songs_model, filtered)
        self._albums = group_albums(filtered)
        self._populate_albums_grid(self._albums)
        self._artists = group_artists(filtered)
        self._populate_artists_list(self._artists)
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

    def _populate_artists_list(self, artists: List[Artist]):
        self.artists_list.clear()
        for art in artists:
            name = art.name or t("unknown_artist")
            self.artists_list.addItem(f"{name} ({art.track_count})")
        if artists:
            self.artists_list.setCurrentRow(0)
        else:
            self.artist_tracks_model.clear()

    def _refresh_active_markers(self):
        cur_path = _norm_path(self.queue.current.path) if self.queue.current else ""
        for model in (self.songs_model, self.album_tracks_model, self.artist_tracks_model, self.pl_tracks_model, self.queue_model):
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
        for v in (self.songs_view, self.albums_grid, self.album_tracks_view, self.artist_tracks_view, self.pl_tracks_view, self.queue_view):
            v.viewport().update()

    def _manage_folders(self):
        dlg = QDialog(self)
        dlg.setWindowTitle(t("folders_title"))
        dlg.resize(420, 280)
        lay = QVBoxLayout(dlg)
        lw = QListWidget()
        folders = self.store.folders()
        for f in folders:
            lw.addItem(f)
        lay.addWidget(lw, 1)
        btns = QHBoxLayout()
        btn_rem = QPushButton(t("remove_folder"))
        btn_close = QPushButton(t("back"))
        btns.addWidget(btn_rem)
        btns.addStretch(1)
        btns.addWidget(btn_close)
        lay.addLayout(btns)

        def remove_selected():
            it = lw.currentItem()
            if not it:
                return
            self.store.remove_folder(it.text())
            lw.takeItem(lw.row(it))
            self._set_library_tracks(self.store.all_tracks())

        btn_rem.clicked.connect(remove_selected)
        btn_close.clicked.connect(dlg.accept)
        dlg.exec()

    # ---- álbumes y artistas ----
    def _show_albums_grid(self):
        self._selected_album = None
        self._album_header.setVisible(False)
        self._album_inner.setCurrentIndex(0)

    def _open_album(self, index: QModelIndex):
        alb = index.data(ALBUM_ROLE)
        if alb is None:
            return
        self._selected_album = alb
        self.lbl_album_title.setText(f"{alb.title or t('unknown_album')} — {alb.artist or t('unknown_artist')}")
        self._album_header.setVisible(True)
        self._populate_track_model(self.album_tracks_model, alb.tracks)
        self._album_inner.setCurrentIndex(1)

    def _play_album(self, index: QModelIndex):
        alb = index.data(ALBUM_ROLE)
        if alb and alb.tracks:
            self.queue.set_items(alb.tracks, start=0)
            self._play_current()

    def _open_artist_row(self, row: int):
        if 0 <= row < len(self._artists):
            self._selected_artist = self._artists[row]
            self._populate_track_model(self.artist_tracks_model, self._selected_artist.tracks)

    # ---- playlists ----
    def _refresh_playlists(self):
        cur_id = self._current_playlist_id()
        self.playlists_list.clear()
        for pid, name, count in self.store.playlists():
            it = QListWidgetItem(f"{name} ({count})")
            it.setData(Qt.ItemDataRole.UserRole, pid)
            self.playlists_list.addItem(it)
            if pid == cur_id:
                self.playlists_list.setCurrentItem(it)
        if self.playlists_list.currentRow() < 0 and self.playlists_list.count():
            self.playlists_list.setCurrentRow(0)
        elif self.playlists_list.count() == 0:
            self.pl_tracks_model.clear()

    def _current_playlist_id(self) -> Optional[int]:
        it = self.playlists_list.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _open_playlist_row(self, _row: int):
        pid = self._current_playlist_id()
        if pid is None:
            self.pl_tracks_model.clear()
            return
        tracks = self.store.tracks_by_paths(self.store.playlist_paths(pid))
        self._populate_track_model(self.pl_tracks_model, tracks)

    def _new_playlist(self):
        name, ok = QInputDialog.getText(self, t("new_playlist"), t("playlist_name_prompt"))
        if ok and name.strip():
            try:
                self.store.create_playlist(name.strip())
                self._refresh_playlists()
            except Exception:
                pass

    def _rename_playlist(self):
        pid = self._current_playlist_id()
        if pid is None:
            return
        name, ok = QInputDialog.getText(self, t("rename_playlist"), t("playlist_name_prompt"))
        if ok and name.strip():
            try:
                self.store.rename_playlist(pid, name.strip())
                self._refresh_playlists()
            except Exception:
                pass

    def _delete_playlist(self):
        pid = self._current_playlist_id()
        if pid is not None:
            self.store.delete_playlist(pid)
            self._refresh_playlists()

    # ---- menús contextuales ----
    def _track_context_menu(self, view: QListView, model: QStandardItemModel, pos):
        idx = view.indexAt(pos)
        if not idx.isValid():
            return
        trk: TrackInfo = idx.data(TRACK_ROLE)
        menu = QMenu(self)
        act_play = menu.addAction(t("play_now"))
        act_q = menu.addAction(t("add_to_queue"))
        pl_menu = menu.addMenu(t("add_to_playlist"))
        playlists = self.store.playlists()
        pl_actions = {}
        for pid, name, _cnt in playlists:
            pl_actions[pl_menu.addAction(name)] = pid
        act_new = pl_menu.addAction("+ " + t("new_playlist"))

        chosen = menu.exec(view.viewport().mapToGlobal(pos))
        if chosen is None:
            return
        if chosen == act_play:
            self._play_from_model(model, idx.row())
        elif chosen == act_q:
            self.queue.append(trk)
            if self._content_stack.currentIndex() == 2:
                self._populate_track_model(self.queue_model, self.queue.items)
        elif chosen == act_new:
            name, ok = QInputDialog.getText(self, t("new_playlist"), t("playlist_name_prompt"))
            if ok and name.strip():
                try:
                    pid = self.store.create_playlist(name.strip())
                    self.store.playlist_add(pid, [trk.path])
                    self._refresh_playlists()
                except Exception:
                    pass
        elif chosen in pl_actions:
            self.store.playlist_add(pl_actions[chosen], [trk.path])
            self._refresh_playlists()

    def _playlist_track_menu(self, pos):
        idx = self.pl_tracks_view.indexAt(pos)
        pid = self._current_playlist_id()
        if not idx.isValid() or pid is None:
            return
        trk: TrackInfo = idx.data(TRACK_ROLE)
        menu = QMenu(self)
        act_play = menu.addAction(t("play_now"))
        act_rem = menu.addAction(t("remove_from_list"))
        chosen = menu.exec(self.pl_tracks_view.viewport().mapToGlobal(pos))
        if chosen == act_play:
            self._play_from_model(self.pl_tracks_model, idx.row())
        elif chosen == act_rem:
            self.store.playlist_remove(pid, [trk.path])
            self._refresh_playlists()

    def _queue_track_menu(self, pos):
        idx = self.queue_view.indexAt(pos)
        if not idx.isValid():
            return
        menu = QMenu(self)
        act_play = menu.addAction(t("play_now"))
        act_rem = menu.addAction(t("remove_from_list"))
        chosen = menu.exec(self.queue_view.viewport().mapToGlobal(pos))
        if chosen == act_play:
            self._play_row(idx.row())
        elif chosen == act_rem:
            self.queue.remove_at(idx.row())
            self._populate_track_model(self.queue_model, self.queue.items)

    # ---- reproducción ----
    def _model_tracks(self, model: QStandardItemModel) -> List[TrackInfo]:
        return [model.item(r).data(TRACK_ROLE) for r in range(model.rowCount())]

    def _play_from_model(self, model: QStandardItemModel, row: int):
        tracks = self._model_tracks(model)
        if not tracks or not (0 <= row < len(tracks)):
            return
        self.queue.set_items(tracks, start=row)
        self._play_current()

    def _play_row(self, row: int):
        if self.queue.jump(row) is not None:
            self._play_current()

    def _play_current(self):
        track = self.queue.current
        if track is None:
            return
        self.engine.load(track.path)
        info = read_track(track.path, with_cover=True)
        self._current_cover_bytes = info.cover
        self.lbl_title.setText(info.title)
        self.lbl_artist.setText(" · ".join(x for x in (info.artist, info.album) if x))
        self._set_bar_cover(info.cover)
        self.lyrics_view.set_track(track.path, info.title, info.artist, info.cover, info.duration_s)
        if self._mini is not None:
            self._mini.set_track(info.title, info.artist, info.cover)
        if self._content_stack.currentIndex() == 2:
            self._populate_track_model(self.queue_model, self.queue.items)
        self._refresh_active_markers()
        self.track_changed.emit(info, info.cover)

    def _set_bar_cover(self, cover_bytes: Optional[bytes]):
        pix = QPixmap()
        if cover_bytes and pix.loadFromData(cover_bytes):
            scaled = pix.scaled(52, 52, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            out = QPixmap(52, 52)
            out.fill(Qt.GlobalColor.transparent)
            p = QPainter(out)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            path = QPainterPath()
            path.addRoundedRect(0, 0, 52, 52, 6, 6)
            p.setClipPath(path)
            p.drawPixmap(0, 0, scaled)
            p.end()
            self.cover.setIcon(out)
        else:
            self.cover.setIcon(make_player_icon("nav", theme_color("icon", "#e6e6e6"), 26))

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
        self.lbl_title.setText(t("nothing"))
        self.lbl_artist.clear()
        self._set_bar_cover(None)
        self._populate_track_model(self.queue_model, [])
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
    def toggle_lyrics(self):
        self._main_stack.setCurrentIndex(0 if self._main_stack.currentIndex() == 1 else 1)

    def toggle_fullscreen_lyrics(self):
        win = self.window()
        if win is None:
            return
        if win.isFullScreen():
            win.showNormal()
        else:
            self._main_stack.setCurrentIndex(1)
            win.showFullScreen()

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

        if self._mini.isVisible():
            self._mini.hide()
            return
        cur = self.queue.current
        self._mini.set_track(
            cur.title if cur else t("nothing"),
            cur.artist if cur else "",
            self._current_cover_bytes,
        )
        self._mini.set_state(
            self.engine.is_playing, self.queue.shuffle, self.queue.repeat_mode, self.volume.value()
        )
        self._mini.set_position(self.engine.position_ms(), self.engine.duration_ms())
        self._mini.show()
        self._mini.raise_()

    def _restore_from_mini(self):
        if self._mini is not None:
            self._mini.hide()
        win = self.window()
        if win is not None:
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

    def _on_duration(self, ms: int):
        self.seek.setRange(0, ms)
        self.lbl_dur.setText(_fmt(ms))

    def _on_playing(self, playing: bool):
        self._refresh_control_icons()
        self.playing_changed.emit(playing)

    def _seek_released(self):
        self._seeking = False
        self.engine.seek(self.seek.value())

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
        for w in list(self._workers):
            w.cancel()
        self._thumb_worker.stop()
        if self._mini is not None:
            self._mini.close()
        self.engine.release()
