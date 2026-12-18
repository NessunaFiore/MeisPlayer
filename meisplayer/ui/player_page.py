"""Página 'Reproductor' (Biblioteca Canciones/Álbumes+Playlists/Artistas + Cola + Letras + Mini-Player + Streaming)."""

import os
import threading
from typing import Dict, List, Optional

from PySide6.QtCore import QModelIndex, QObject, QPoint, QSize, Qt, Signal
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
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from meisplayer.library import (
    AUDIO_EXTENSIONS,
    FAVORITES_PLAYLIST_ID,
    Album,
    Artist,
    FavoritesService,
    LibraryStore,
    Playlist,
    PlaylistService,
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
from meisplayer.player.stream_resolver import stream_resolver
from meisplayer.ui.widgets.safe_controls import SafeSlider as ClickableSlider
from meisplayer.ui.context_menu import MenuSource
from meisplayer.ui.delegates import (
    ACTIVE_ROLE,
    ALBUM_ROLE,
    ARTIST_ROLE,
    PLAYLIST_ROLE,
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
from meisplayer.ui.playlist_editor_dialog import PlaylistEditorDialog
from meisplayer.ui.strings import t
from meisplayer.ui.widgets.safe_controls import SafeComboBox
from meisplayer.ui.theme.responsive_layout import compute_responsive_scale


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
        import urllib.request

        while not self._stop:
            with self._lock:
                if not self._pending:
                    self._running = False
                    return
                path, key = self._pending.pop(0)
            data = None
            if isinstance(path, str) and path.startswith(("http://", "https://")):
                try:
                    req = urllib.request.Request(
                        path,
                        headers={"User-Agent": "Mozilla/5.0"},
                    )
                    with urllib.request.urlopen(req, timeout=8) as resp:
                        data = resp.read()
                except Exception:
                    data = None
            else:
                data = read_cover(path)
            if data and ensure_thumbnail(key, data):
                self.ready.emit(key)

    def stop(self):
        self._stop = True


class PlayerPage(QWidget):
    track_changed = Signal(object, object)
    playing_changed = Signal(bool)
    seeked = Signal(int)
    sidebar_tint_changed = Signal(object)  # QColor | None
    _stream_url_ready = Signal(str, str, bool, str)  # (track_id, stream_url, autoplay, error)
    _stream_cover_ready = Signal(str, bytes)  # (track_id, cover_bytes)

    def __init__(self, parent=None, store: Optional[LibraryStore] = None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.store = store or LibraryStore()
        self.playlist_service = PlaylistService(store=self.store, parent=self)
        self.favorites_service = FavoritesService(self.playlist_service, parent=self)
        self._context_menu_service = None
        self.engine = PlayerEngine(self)
        self.queue: PlayQueue[TrackInfo] = PlayQueue()
        self._all_tracks: List[TrackInfo] = []
        self._tracks_by_path: Dict[str, TrackInfo] = {}
        self._albums: List[Album] = []
        self._artists: List[Artist] = []
        self._active_playlist_id: Optional[str] = None
        self._active_album_title: str = ""
        self._current_cover_bytes: Optional[bytes] = None
        self._dominant_color: Optional[QColor] = None
        self._seeking = False
        self._showing_queue = False
        self._cover_px = 52
        self._lyrics_layout_active = False
        self._compact_mode = False
        self._pending_seek_ms = 0
        self._last_saved_pos_s = -1
        self._stream_renewed_for_current = False
        self._stream_cover_cache: Dict[str, bytes] = {}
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

    def set_context_menu_service(self, service) -> None:
        self._context_menu_service = service

    def play_streaming_queue(
        self,
        tracks: List[TrackInfo],
        start_index: int = 0,
        autoplay: bool = True,
    ) -> None:
        """Reproduce pistas en streaming sin agregarlas a la biblioteca ni al historial."""
        if not tracks:
            return
        clamped = max(0, min(len(tracks) - 1, int(start_index)))
        self.queue.set_items(list(tracks), start=clamped)
        self._play_current(autoplay=autoplay)

    def set_radio_upcoming_tracks(self, seed_track_id: str, radio_tracks: List[TrackInfo]) -> None:
        """Adjunta una radio personalizada inmediatamente después de la canción actual."""
        cur = self.queue.current
        if cur is None or cur.track_id != seed_track_id or not radio_tracks:
            return
        filtered = [t for t in radio_tracks if t.track_id != seed_track_id]
        if not filtered:
            return
        # Conserva la canción actual reproduciéndose sin interrumpirla y reemplaza las siguientes
        self.queue._items = [cur] + filtered
        self.queue._index = 0
        self.queue._order = list(range(len(self.queue._items)))
        self._refresh_queue_view()
        self._preload_next_streaming_if_needed()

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
        return ClickableSlider.build_stylesheet(
            accent=theme_color("accent", "#e879b9"),
            track="rgba(255,255,255,0.18)",
            handle=theme_color("foreground", "#ffffff"),
            groove_height=4,
            handle_size=12,
        )

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 8, 20, 12)
        root.setSpacing(4)
        self._root_layout = root

        bar_wrap = QWidget()
        bar_wrap.setObjectName("playerBar")
        bar_wrap.setStyleSheet("QWidget#playerBar, QWidget#barWrapper{background:transparent;}")
        bar_wrap.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        bar_wrap.customContextMenuRequested.connect(
            lambda pos: self._open_current_track_menu(
                bar_wrap.mapToGlobal(pos), MenuSource.NOW_PLAYING
            )
        )
        self._bar_wrap = bar_wrap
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
        self.seek = ClickableSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        self.seek.setMinimumWidth(140)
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
        self.btn_favorite = QPushButton()
        self.btn_favorite.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_favorite.setToolTip("Añadir a Favoritos")
        self.btn_now_playing_more = QPushButton()
        self.btn_now_playing_more.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_now_playing_more.setToolTip("Más opciones")
        self.btn_lyrics = QPushButton()
        self.btn_queue_jump = QPushButton()
        self.btn_vol_icon = QPushButton()
        self.volume = ClickableSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(int(self.engine.volume() * 100))
        self.volume.setFixedWidth(90)
        self.volume.setStyleSheet(self._slider_css())
        self.btn_mini = QPushButton()
        self.btn_fullscreen = QPushButton()
        for b in (
            self.btn_favorite,
            self.btn_now_playing_more,
            self.btn_lyrics,
            self.btn_queue_jump,
            self.btn_vol_icon,
            self.btn_mini,
            self.btn_fullscreen,
        ):
            b.setFixedSize(30, 30)
            b.setStyleSheet(
                "QPushButton{background:transparent;border:none;border-radius:15px;font-size:14pt;}"
                "QPushButton:hover{background:rgba(255,255,255,0.1);}"
            )
        right.addWidget(self.btn_favorite)
        right.addWidget(self.btn_now_playing_more)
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

        self._main_stack = QStackedWidget()
        self._main_stack.setStyleSheet("background: transparent;")
        self._content_stack = QStackedWidget()
        self._content_stack.setStyleSheet("background: transparent;")

        songs_wrap = QWidget()
        songs_wrap.setStyleSheet("background: transparent;")
        swl = QVBoxLayout(songs_wrap)
        swl.setContentsMargins(0, 0, 0, 0)
        swl.setSpacing(2)

        # Cabecera de columnas (# | Título | Duración)
        self._songs_header = QFrame(songs_wrap)
        self._songs_header.setObjectName("songsListHeader")
        self._songs_header.setStyleSheet(
            f"QFrame#songsListHeader {{ background: transparent; "
            f"border-bottom: 1px solid {theme_color('outline', '#3a2d47')}; }}"
        )
        hdr_l = QHBoxLayout(self._songs_header)
        hdr_l.setContentsMargins(9, 4, 47, 6)
        hdr_l.setSpacing(0)
        lbl_col_num = QLabel("#", self._songs_header)
        lbl_col_num.setFixedWidth(28)
        lbl_col_num.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lbl_col_num.setStyleSheet(
            f"color: {theme_color('secondary', '#b0a4bd')}; font-size: 8.5pt; font-weight: 600; background: transparent;"
        )
        self._lbl_col_title = QLabel("TÍTULO", self._songs_header)
        self._lbl_col_title.setStyleSheet(
            f"color: {theme_color('secondary', '#b0a4bd')}; font-size: 8pt; font-weight: 700; letter-spacing: 0.5px; background: transparent;"
        )
        self.status = QLabel("", self._songs_header)
        self.status.setStyleSheet(
            f"color: {theme_color('secondary', '#b0a4bd')}; font-size: 8pt; background: transparent;"
        )
        self._lbl_col_dur = QLabel("DURACIÓN", self._songs_header)
        self._lbl_col_dur.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._lbl_col_dur.setFixedWidth(72)
        self._lbl_col_dur.setStyleSheet(
            f"color: {theme_color('secondary', '#b0a4bd')}; font-size: 8pt; font-weight: 700; letter-spacing: 0.5px; background: transparent;"
        )
        hdr_l.addWidget(lbl_col_num)
        hdr_l.addSpacing(66)
        hdr_l.addWidget(self._lbl_col_title)
        hdr_l.addStretch(1)
        hdr_l.addWidget(self.status)
        hdr_l.addSpacing(14)
        hdr_l.addWidget(self._lbl_col_dur)
        swl.addWidget(self._songs_header)

        self.songs_model = QStandardItemModel(self)
        self.songs_view = self._make_track_list(self.songs_model)
        self.hint = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.hint.setWordWrap(True)
        swl.addWidget(self.songs_view, 1)
        swl.addWidget(self.hint)
        self._content_stack.addWidget(songs_wrap)

        self._album_inner = QStackedWidget()

        albums_grid_wrap = QWidget()
        albums_grid_wrap.setStyleSheet("background: transparent;")
        agwl = QVBoxLayout(albums_grid_wrap)
        agwl.setContentsMargins(0, 0, 0, 0)
        agwl.setSpacing(6)

        albums_top_bar = QHBoxLayout()
        albums_top_bar.setContentsMargins(4, 2, 4, 2)
        self.btn_new_playlist = QPushButton("+ Nueva playlist")
        self.btn_new_playlist.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_new_playlist.setStyleSheet(
            f"QPushButton{{background:{accent};color:{accent_fg};border:none;"
            "border-radius:7px;padding:5px 12px;font-weight:700;}"
        )
        albums_top_bar.addWidget(self.btn_new_playlist)
        albums_top_bar.addStretch(1)
        agwl.addLayout(albums_top_bar)

        self.albums_model = QStandardItemModel(self)
        self.albums_grid = self._make_card_grid(self.albums_model)
        self.albums_grid.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.albums_grid.setItemDelegate(
            AlbumGridDelegate(self._cover_cache, self._thumb_worker.request, self.albums_grid)
        )
        agwl.addWidget(self.albums_grid, 1)
        self._album_inner.addWidget(albums_grid_wrap)

        album_detail_wrap = QWidget()
        album_detail_wrap.setStyleSheet("background: transparent;")
        adwl = QVBoxLayout(album_detail_wrap)
        adwl.setContentsMargins(0, 0, 0, 0)
        adwl.setSpacing(6)

        detail_bar = QHBoxLayout()
        detail_bar.setContentsMargins(4, 2, 4, 4)
        detail_bar.setSpacing(6)
        detail_btn_css = (
            "QPushButton{background:rgba(255,255,255,0.08);color:#f5f5f5;"
            "border:1px solid rgba(255,255,255,0.18);border-radius:7px;padding:4px 10px;}"
            "QPushButton:hover{background:rgba(255,255,255,0.16);}"
        )
        self.btn_album_back = QPushButton("← Volver")
        self.btn_album_back.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_album_back.setStyleSheet(detail_btn_css)
        detail_bar.addWidget(self.btn_album_back)

        self.lbl_detail_title = QLabel("")
        self.lbl_detail_title.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.lbl_detail_title.setStyleSheet(
            f"color: {theme_color('foreground', '#ffffff')}; background: transparent;"
        )
        detail_bar.addWidget(self.lbl_detail_title, 1)

        self.btn_pl_move_up = QPushButton("↑ Subir")
        self.btn_pl_move_down = QPushButton("↓ Bajar")
        self.btn_pl_edit = QPushButton("Editar")
        self.btn_pl_delete = QPushButton("Eliminar")
        for btn in (self.btn_pl_move_up, self.btn_pl_move_down, self.btn_pl_edit, self.btn_pl_delete):
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(detail_btn_css)
            detail_bar.addWidget(btn)

        adwl.addLayout(detail_bar)

        self.album_tracks_model = QStandardItemModel(self)
        self.album_tracks_view = self._make_track_list(self.album_tracks_model)
        adwl.addWidget(self.album_tracks_view, 1)
        self._album_inner.addWidget(album_detail_wrap)

        self._content_stack.addWidget(self._album_inner)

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

        self.queue_model = QStandardItemModel(self)
        self.queue_view = self._make_track_list(self.queue_model)
        self._content_stack.addWidget(self.queue_view)

        # Barra superior adaptable (1 fila en ancho normal, 2 filas cuando se abre la Cola)
        library_panel = QWidget()
        library_panel.setStyleSheet("background: transparent;")
        lib_layout = QVBoxLayout(library_panel)
        lib_layout.setContentsMargins(0, 4, 0, 0)
        lib_layout.setSpacing(6)

        filter_bar_row1 = QHBoxLayout()
        filter_bar_row1.setContentsMargins(0, 2, 0, 2)
        filter_bar_row1.setSpacing(6)
        self._filter_row1 = filter_bar_row1
        self._bottom_layout = filter_bar_row1

        self._filter_row2_widget = QWidget(library_panel)
        self._filter_row2_widget.setStyleSheet("background: transparent;")
        filter_bar_row2 = QHBoxLayout(self._filter_row2_widget)
        filter_bar_row2.setContentsMargins(0, 0, 0, 4)
        filter_bar_row2.setSpacing(6)
        self._filter_row2 = filter_bar_row2
        self._filter_row2_widget.setVisible(False)
        self._filter_stacked = False

        self._sub_group = QButtonGroup(self)
        self._sub_group.setExclusive(True)
        self.btn_sub_songs = QPushButton()
        self.btn_sub_albums = QPushButton()
        self.btn_sub_artists = QPushButton()
        bottom_btn_css = (
            "QPushButton{background:rgba(255,255,255,0.06);color:#f5f5f5;"
            "border:1px solid rgba(255,255,255,0.14);border-radius:9px;padding:6px 12px;}"
            "QPushButton:hover{background:rgba(255,255,255,0.14);}"
            f"QPushButton:checked{{background:rgba(255,255,255,0.16);border-color:{accent};}}"
        )
        for idx, b in enumerate((self.btn_sub_songs, self.btn_sub_albums, self.btn_sub_artists)):
            b.setCheckable(True)
            b.setStyleSheet(bottom_btn_css)
            self._sub_group.addButton(b, idx)
            filter_bar_row1.addWidget(b)
        self.btn_sub_songs.setChecked(True)

        self.search_edit = QLineEdit()
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setMinimumWidth(140)
        self.search_edit.setMaximumWidth(280)
        self.search_edit.setStyleSheet(
            "QLineEdit{background:rgba(255,255,255,0.05);color:#f5f5f5;"
            "border:1px solid rgba(255,255,255,0.12);border-radius:16px;padding:6px 14px;}"
        )
        filter_bar_row1.addWidget(self.search_edit, 1)

        self.sort_combo = SafeComboBox()
        self.sort_combo.addItem("Agregado recientemente", "added")
        self.sort_combo.addItem("Título (A-Z)", "title")
        self.sort_combo.addItem("Artista", "artist")
        self.sort_combo.addItem("Duración", "duration")
        saved_sort = self.store.get("library_sort", "artist")
        idx_sort = self.sort_combo.findData(saved_sort)
        if idx_sort >= 0:
            self.sort_combo.setCurrentIndex(idx_sort)
        self.sort_combo.setMinimumWidth(145)
        self.sort_combo.setMaximumWidth(185)
        self.sort_combo.currentIndexChanged.connect(self._on_sort_changed)
        filter_bar_row1.addWidget(self.sort_combo)

        self.btn_folder = QPushButton()
        self.btn_files = QPushButton()
        self.btn_folder.setStyleSheet(bottom_btn_css)
        self.btn_files.setStyleSheet(bottom_btn_css)
        filter_bar_row1.addWidget(self.btn_folder)
        filter_bar_row1.addWidget(self.btn_files)

        lib_layout.addLayout(filter_bar_row1)
        lib_layout.addWidget(self._filter_row2_widget)
        lib_layout.addWidget(self._content_stack, 1)

        self._main_stack.addWidget(library_panel)
        self.lyrics_view = LyricsView(self, store=self.store)
        self.lyrics_view._transparent_bg = True
        self.lyrics_view.setStyleSheet("background: transparent;")
        self._main_stack.addWidget(self.lyrics_view)
        root.addWidget(self._main_stack, 1)

        self._refresh_control_icons()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply_responsive_scale(event.size().width(), event.size().height())

    def _apply_responsive_scale(self, width: int, height: int) -> None:
        scale = compute_responsive_scale(width, height)
        self._root_layout.setContentsMargins(
            scale.margin_px,
            max(6, scale.margin_px // 2),
            scale.margin_px,
            max(8, int(scale.margin_px * 0.6)),
        )
        self._root_layout.setSpacing(max(4, scale.spacing_px // 2))

        if not self._lyrics_layout_active:
            self._cover_px = scale.cover_px
            self.cover.setFixedSize(scale.cover_px, scale.cover_px)
            self.cover.setIconSize(QSize(scale.cover_px, scale.cover_px))
            self._set_bar_cover(self._current_cover_bytes)

        self.lbl_title.setFont(QFont("Segoe UI", scale.body_pt, QFont.Weight.Bold))
        self.lbl_artist.setFont(QFont("Segoe UI", scale.small_pt))

        compact = scale.is_compact
        self._compact_mode = compact
        btn_side = 28 if compact else (34 if scale.is_large else 31)
        play_side = 34 if compact else (42 if scale.is_large else 38)
        for btn in (
            self.btn_shuffle, self.btn_prev, self.btn_next, self.btn_repeat,
            self.btn_favorite, self.btn_now_playing_more, self.btn_lyrics,
            self.btn_queue_jump, self.btn_vol_icon, self.btn_mini, self.btn_fullscreen,
        ):
            btn.setVisible(True)
            btn.setFixedSize(btn_side, btn_side)
        self.btn_play.setFixedSize(play_side, play_side)
        accent = theme_color("accent", "#e879b9")
        accent_fg = theme_color("accent_foreground", "#141414")
        self.btn_play.setStyleSheet(
            f"QPushButton{{background:{accent};color:{accent_fg};border:none;"
            f"border-radius:{play_side // 2}px;}}"
            "QPushButton:hover{opacity:0.9;}"
        )
        self.btn_folder.setVisible(True)
        self.btn_files.setVisible(True)
        self.volume.setFixedWidth(58 if compact else (104 if scale.is_large else 84))
        self.seek.setMinimumWidth(96 if compact else (220 if scale.is_large else 160))

        # Cuando el ancho disponible es estrecho (ej. con la Cola desplegada),
        # mueve búsqueda + añadir carpeta + añadir archivos a una segunda fila limpia.
        should_stack = width < 820
        if should_stack != self._filter_stacked:
            self._filter_stacked = should_stack
            self._reflow_filter_bar(should_stack)

    def _reflow_filter_bar(self, stacked: bool) -> None:
        for w in (self.search_edit, self.btn_folder, self.btn_files):
            self._filter_row1.removeWidget(w)
            self._filter_row2.removeWidget(w)
        if stacked:
            self.search_edit.setMaximumWidth(16777215)
            self._filter_row2.addWidget(self.search_edit, 1)
            self._filter_row2.addWidget(self.btn_folder)
            self._filter_row2.addWidget(self.btn_files)
            self._filter_row2_widget.setVisible(True)
        else:
            self.search_edit.setMaximumWidth(280)
            self._filter_row2_widget.setVisible(False)
            self._filter_row1.insertWidget(3, self.search_edit, 1)
            self._filter_row1.addWidget(self.btn_folder)
            self._filter_row1.addWidget(self.btn_files)

    def _make_track_list(self, model: QStandardItemModel) -> QListView:
        lv = QListView()
        lv.setModel(model)
        lv.setMouseTracking(True)
        lv.setUniformItemSizes(True)
        lv.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        lv.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        lv.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        lv.setFrameShape(QListView.Shape.NoFrame)
        lv.setStyleSheet("QListView{background:transparent;border:none;outline:none;}")
        lv.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        lv.setItemDelegate(
            LibraryTrackDelegate(
                self._cover_cache,
                self._thumb_worker.request,
                lv,
                on_more_clicked=lambda idx, pos, v=lv, m=model: self._open_track_context_menu(
                    v, m, idx, pos
                ),
            )
        )
        return lv

    def _make_card_grid(self, model: QStandardItemModel) -> QListView:
        gv = QListView()
        gv.setViewMode(QListView.ViewMode.IconMode)
        gv.setResizeMode(QListView.ResizeMode.Adjust)
        gv.setMovement(QListView.Movement.Static)
        gv.setSpacing(8)
        gv.setMouseTracking(True)
        gv.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        gv.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        gv.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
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

        self.btn_new_playlist.clicked.connect(self._create_playlist_dialog)
        self.btn_album_back.clicked.connect(self._back_to_albums_grid)
        self.btn_pl_edit.clicked.connect(self._edit_active_playlist)
        self.btn_pl_delete.clicked.connect(self._delete_active_playlist)
        self.btn_pl_move_up.clicked.connect(lambda: self._move_selected_playlist_track(-1))
        self.btn_pl_move_down.clicked.connect(lambda: self._move_selected_playlist_track(1))

        self.songs_view.doubleClicked.connect(lambda idx: self._play_from_model(self.songs_model, idx.row()))
        self.album_tracks_view.doubleClicked.connect(lambda idx: self._play_from_model(self.album_tracks_model, idx.row()))
        self.artist_tracks_view.doubleClicked.connect(lambda idx: self._play_from_model(self.artist_tracks_model, idx.row()))
        self.queue_view.doubleClicked.connect(lambda idx: self._play_upcoming_row(idx.row()))

        for lv, m in (
            (self.songs_view, self.songs_model),
            (self.album_tracks_view, self.album_tracks_model),
            (self.artist_tracks_view, self.artist_tracks_model),
            (self.queue_view, self.queue_model),
        ):
            lv.customContextMenuRequested.connect(
                lambda pos, v=lv, mod=m: self._on_view_context_menu(v, mod, pos)
            )

        self.albums_grid.clicked.connect(self._open_album_or_playlist)
        self.albums_grid.doubleClicked.connect(self._play_album_or_playlist)
        self.albums_grid.customContextMenuRequested.connect(self._albums_grid_context_menu)
        self.artists_grid.clicked.connect(self._open_artist)
        self.artists_grid.doubleClicked.connect(self._play_artist)

        self._main_stack.currentChanged.connect(self._on_main_stack_changed)
        self.cover.clicked.connect(self.toggle_lyrics)
        self.btn_favorite.clicked.connect(self._toggle_current_favorite)
        self.btn_now_playing_more.clicked.connect(
            lambda: self._open_current_track_menu(
                self.btn_now_playing_more.mapToGlobal(
                    self.btn_now_playing_more.rect().bottomLeft()
                ),
                MenuSource.NOW_PLAYING,
            )
        )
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
        self.engine.error.connect(self._on_engine_error)

        self.playlist_service.changed.connect(self._on_playlists_changed)
        self._stream_url_ready.connect(self._on_stream_url_ready)
        self._stream_cover_ready.connect(self._on_stream_cover_ready)

    def _on_engine_error(self, msg: str) -> None:
        cur = self.queue.current
        if cur is not None and cur.is_streaming and not self._stream_renewed_for_current:
            self._stream_renewed_for_current = True
            stream_resolver.invalidate(cur.share_url or cur.path)
            self._play_streaming_track(cur, autoplay=True)
            return
        self.status.setText(t("error", msg=msg))

    def retranslate(self):
        from Conf_idioma.idioma_manager import obtener_idioma

        lang = obtener_idioma()
        _hdr_title = {"esp": "TÍTULO", "eng": "TITLE", "prt": "TÍTULO", "itl": "TITOLO"}
        _hdr_dur = {"esp": "DURACIÓN", "eng": "TIME", "prt": "DURAÇÃO", "itl": "DURATA"}
        self._lbl_col_title.setText(_hdr_title.get(lang, "TÍTULO"))
        self._lbl_col_dur.setText(_hdr_dur.get(lang, "DURACIÓN"))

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

        cur = self.queue.current
        is_fav = bool(cur is not None and self.favorites_service.contiene(cur))
        self.btn_favorite.setIcon(
            make_player_icon("heart_filled" if is_fav else "heart", accent if is_fav else fg, 17)
        )
        self.btn_favorite.setIconSize(QSize(17, 17))
        self.btn_favorite.setStyleSheet(
            "QPushButton{background:transparent;border:none;border-radius:15px;}"
            "QPushButton:hover{background:rgba(255,255,255,0.1);}"
        )
        self.btn_favorite.setToolTip("Quitar de Favoritos" if is_fav else "Añadir a Favoritos")
        self.btn_now_playing_more.setIcon(make_player_icon("more", fg, 17))
        self.btn_now_playing_more.setIconSize(QSize(17, 17))
        self.btn_now_playing_more.setStyleSheet(
            "QPushButton{background:transparent;border:none;border-radius:15px;}"
            "QPushButton:hover{background:rgba(255,255,255,0.1);}"
        )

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
            self._mini.set_favorite(is_fav)
            self._mini.set_state(
                self.engine.is_playing, self.queue.shuffle, self.queue.repeat_mode, self.volume.value()
            )

    def _resolve_list_source(self, view: QListView) -> MenuSource:
        if view is self.songs_view:
            return MenuSource.LIBRARY
        if view is self.artist_tracks_view:
            return MenuSource.ARTIST
        if view is self.queue_view:
            return MenuSource.QUEUE
        if view is self.album_tracks_view:
            if self._active_playlist_id == FAVORITES_PLAYLIST_ID:
                return MenuSource.FAVORITES
            if self._active_playlist_id:
                return MenuSource.PLAYLIST
            return MenuSource.ALBUM
        return MenuSource.LIBRARY

    def _on_view_context_menu(self, view: QListView, model: QStandardItemModel, pos: QPoint):
        idx = view.indexAt(pos)
        if not idx.isValid():
            return
        global_pos = view.viewport().mapToGlobal(pos)
        self._open_track_context_menu(view, model, idx, global_pos)

    def _open_track_context_menu(
        self,
        view: QListView,
        model: QStandardItemModel,
        idx: QModelIndex,
        global_pos: QPoint,
    ):
        if not idx.isValid() or self._context_menu_service is None:
            return
        trk: TrackInfo = idx.data(TRACK_ROLE)
        if trk is None:
            return
        source = self._resolve_list_source(view)
        ctx = self._context_menu_service.build_context(
            track=trk,
            source=source,
            playlist_id=self._active_playlist_id if view is self.album_tracks_view else None,
            queue_index=idx.row() if view is self.queue_view else None,
            row_tracks=self._model_tracks(model),
            row_index=idx.row(),
        )
        self._context_menu_service.open_menu(ctx, global_pos)

    def _open_current_track_menu(
        self,
        global_pos: QPoint,
        source: MenuSource,
        anchor_window: Optional[QWidget] = None,
    ):
        cur = self.queue.current
        if cur is None or self._context_menu_service is None:
            return
        ctx = self._context_menu_service.build_context(
            track=cur,
            source=source,
        )
        self._context_menu_service.open_menu(ctx, global_pos, anchor_window=anchor_window)

    def has_album(self, album_name: str) -> bool:
        needle = (album_name or "").strip().casefold()
        return bool(needle and any((a.title or "").strip().casefold() == needle for a in self._albums))

    def open_album_by_name(self, album_name: str) -> None:
        needle = (album_name or "").strip().casefold()
        for alb in self._albums:
            if (alb.title or "").strip().casefold() == needle:
                self._show_library_tab(1)
                self._active_playlist_id = None
                self._active_album_title = alb.title or t("unknown_album")
                self.lbl_detail_title.setText(self._active_album_title)
                self.btn_pl_move_up.setVisible(False)
                self.btn_pl_move_down.setVisible(False)
                self.btn_pl_edit.setVisible(False)
                self.btn_pl_delete.setVisible(False)
                self._populate_track_model(self.album_tracks_model, alb.tracks)
                self._album_inner.setCurrentIndex(1)
                return

    def has_artist(self, artist_name: str) -> bool:
        needle = (artist_name or "").strip().casefold()
        return bool(needle and any((a.name or "").strip().casefold() == needle for a in self._artists))

    def open_artist_by_name(self, artist_name: str) -> None:
        needle = (artist_name or "").strip().casefold()
        for art in self._artists:
            if (art.name or "").strip().casefold() == needle:
                self._show_library_tab(2)
                self._populate_track_model(self.artist_tracks_model, art.tracks)
                self._artist_inner.setCurrentIndex(1)
                return

    def is_in_library(self, path: str) -> bool:
        return bool(path and _norm_path(path) in self._tracks_by_path)

    def remove_track_from_library(self, path: str) -> None:
        if not path:
            return
        np = _norm_path(path)
        self.store.delete_tracks([np])
        self._tracks_by_path.pop(np, None)
        self._set_library_tracks(list(self._tracks_by_path.values()))

    def _show_library_tab(self, idx: int):
        self._showing_queue = False
        self._main_stack.setCurrentIndex(0)
        self._emit_sidebar_tint()
        self.update()
        self._content_stack.setCurrentIndex(idx)
        if idx == 1:
            self._back_to_albums_grid()
        elif idx == 2:
            self._artist_inner.setCurrentIndex(0)
        self._refresh_control_icons()

    def _back_to_albums_grid(self):
        self._active_playlist_id = None
        self._active_album_title = ""
        self._album_inner.setCurrentIndex(0)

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

    def _sort_tracks(self, tracks: List[TrackInfo]) -> List[TrackInfo]:
        mode = self.sort_combo.currentData() if hasattr(self, "sort_combo") else "artist"
        if mode == "added":
            return list(tracks)
        if mode == "title":
            return sorted(tracks, key=lambda trk: (trk.title.casefold(), trk.artist.casefold()))
        if mode == "duration":
            return sorted(tracks, key=lambda trk: (trk.duration_s, trk.title.casefold()))
        return sorted(
            tracks,
            key=lambda trk: (trk.artist.casefold(), trk.album.casefold(), trk.track_no, trk.title.casefold()),
        )

    def _on_sort_changed(self):
        mode = self.sort_combo.currentData() or "artist"
        self.store.set("library_sort", mode)
        self._set_library_tracks(self._all_tracks)
        if not self.queue.shuffle and self.queue.current is not None and not self.queue.current.is_streaming:
            self._rebuild_queue_from_library_order()

    def _rebuild_queue_from_library_order(self):
        cur = self.queue.current
        ordered = self._model_tracks(self.songs_model) or list(self._all_tracks)
        if not ordered:
            return
        start_idx = 0
        if cur is not None:
            cur_norm = _norm_path(cur.path)
            for i, trk in enumerate(ordered):
                if _norm_path(trk.path) == cur_norm:
                    start_idx = i
                    break
        self.queue.set_items(ordered, start=start_idx)
        self._refresh_queue_view()

    def _set_library_tracks(self, tracks: List[TrackInfo]):
        self._all_tracks = self._sort_tracks(tracks)
        self._tracks_by_path = {_norm_path(trk.path): trk for trk in self._all_tracks}
        self._apply_filter()

    def _apply_filter(self):
        query = self.search_edit.text()
        filtered = filter_tracks(self._all_tracks, query)
        self._populate_track_model(self.songs_model, filtered)
        self._albums = group_albums(filtered)
        self._populate_albums_grid(self._albums, query)
        self._artists = group_artists(filtered)
        self._populate_artists_grid(self._artists)
        self.hint.setVisible(len(self._all_tracks) == 0)
        self.songs_view.setVisible(len(self._all_tracks) > 0)
        self.status.setText(t("done", n=len(self._all_tracks)))

    def _populate_track_model(self, model: QStandardItemModel, tracks: List[TrackInfo]):
        model.clear()
        cur_id = self.queue.current.track_id if self.queue.current else ""
        for trk in tracks:
            item = QStandardItem()
            item.setEditable(False)
            item.setData(trk, TRACK_ROLE)
            item.setData(bool(cur_id and trk.track_id == cur_id), ACTIVE_ROLE)
            model.appendRow(item)

    def _populate_albums_grid(self, albums: List[Album], query: str = ""):
        self.albums_model.clear()
        needle = (query or "").strip().casefold()

        for pl in self.playlist_service.listar():
            if needle and needle not in pl.name.casefold() and not pl.is_favorites:
                continue
            item = QStandardItem()
            item.setEditable(False)
            item.setData(pl, PLAYLIST_ROLE)
            self.albums_model.appendRow(item)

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
        cur_id = self.queue.current.track_id if self.queue.current else ""
        for model in (self.songs_model, self.album_tracks_model, self.artist_tracks_model, self.queue_model):
            for row in range(model.rowCount()):
                it = model.item(row)
                trk = it.data(TRACK_ROLE)
                active = bool(cur_id and trk and trk.track_id == cur_id)
                if bool(it.data(ACTIVE_ROLE)) != active:
                    it.setData(active, ACTIVE_ROLE)

    def _on_playlists_changed(self):
        self._populate_albums_grid(self._albums, self.search_edit.text())
        if self._active_playlist_id:
            pl = self.playlist_service.obtener(self._active_playlist_id)
            if pl is None:
                self._back_to_albums_grid()
            else:
                self._open_playlist_detail(pl)
        self._refresh_control_icons()

    def _toggle_current_favorite(self):
        cur = self.queue.current
        if cur is None:
            return
        added = self.favorites_service.alternar(cur)
        self._refresh_control_icons()
        if self._context_menu_service is not None:
            self._context_menu_service.show_toast(
                "Agregada a favoritos" if added else "Quitada de favoritos"
            )

    def _create_playlist_dialog(self):
        dialog = PlaylistEditorDialog(parent=self)
        if dialog.exec() == dialog.DialogCode.Accepted:
            try:
                self.playlist_service.crear(
                    dialog.playlist_name,
                    cover_image_path=dialog.selected_cover_path,
                )
            except Exception as error:
                QMessageBox.warning(self, "Error", str(error))

    def _edit_playlist_dialog(self, playlist: Playlist):
        dialog = PlaylistEditorDialog(playlist=playlist, parent=self)
        if dialog.exec() == dialog.DialogCode.Accepted:
            try:
                if not playlist.is_favorites and dialog.playlist_name != playlist.name:
                    self.playlist_service.renombrar(playlist.playlist_id, dialog.playlist_name)
                if dialog.selected_cover_path:
                    self.playlist_service.actualizar_portada(
                        playlist.playlist_id, dialog.selected_cover_path
                    )
                elif dialog.should_remove_cover:
                    self.playlist_service.quitar_portada(playlist.playlist_id)
            except Exception as error:
                QMessageBox.warning(self, "Error", str(error))

    def _delete_playlist_confirm(self, playlist: Playlist):
        if playlist.is_favorites:
            return
        ans = QMessageBox.question(
            self,
            "Eliminar playlist",
            f"¿Eliminar la playlist '{playlist.name}'?\n"
            "Tus archivos de audio no se borrarán del disco.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.playlist_service.eliminar(playlist.playlist_id)

    def _edit_active_playlist(self):
        if not self._active_playlist_id:
            return
        pl = self.playlist_service.obtener(self._active_playlist_id)
        if pl is not None:
            self._edit_playlist_dialog(pl)

    def _delete_active_playlist(self):
        if not self._active_playlist_id:
            return
        pl = self.playlist_service.obtener(self._active_playlist_id)
        if pl is not None:
            self._delete_playlist_confirm(pl)

    def _move_selected_playlist_track(self, delta: int):
        if not self._active_playlist_id:
            return
        idx = self.album_tracks_view.currentIndex()
        if not idx.isValid():
            return
        src = idx.row()
        dst = src + delta
        if self.playlist_service.reordenar(self._active_playlist_id, src, dst):
            new_idx = self.album_tracks_model.index(dst, 0)
            self.album_tracks_view.setCurrentIndex(new_idx)

    def _open_playlist_detail(self, playlist: Playlist):
        self._active_playlist_id = playlist.playlist_id
        self._active_album_title = playlist.name
        prefix = "♥ " if playlist.is_favorites else ""
        self.lbl_detail_title.setText(f"{prefix}{playlist.name} ({playlist.track_count})")
        self.btn_pl_move_up.setVisible(True)
        self.btn_pl_move_down.setVisible(True)
        self.btn_pl_edit.setVisible(True)
        self.btn_pl_delete.setVisible(not playlist.is_favorites)
        self._populate_track_model(self.album_tracks_model, playlist.tracks)
        self._album_inner.setCurrentIndex(1)

    def _open_album_or_playlist(self, index: QModelIndex):
        playlist = index.data(PLAYLIST_ROLE)
        if playlist is not None:
            self._open_playlist_detail(playlist)
            return
        alb = index.data(ALBUM_ROLE)
        if alb is None:
            return
        self._active_playlist_id = None
        self._active_album_title = alb.title or t("unknown_album")
        self.lbl_detail_title.setText(self._active_album_title)
        self.btn_pl_move_up.setVisible(False)
        self.btn_pl_move_down.setVisible(False)
        self.btn_pl_edit.setVisible(False)
        self.btn_pl_delete.setVisible(False)
        self._populate_track_model(self.album_tracks_model, alb.tracks)
        self._album_inner.setCurrentIndex(1)

    def _play_album_or_playlist(self, index: QModelIndex):
        playlist = index.data(PLAYLIST_ROLE)
        if playlist is not None:
            if playlist.tracks:
                self.queue.set_items(playlist.tracks, start=0)
                self._play_current()
            return
        alb = index.data(ALBUM_ROLE)
        if alb and alb.tracks:
            self.queue.set_items(alb.tracks, start=0)
            self._play_current()

    def _albums_grid_context_menu(self, pos):
        idx = self.albums_grid.indexAt(pos)
        if not idx.isValid():
            return
        playlist = idx.data(PLAYLIST_ROLE)
        if playlist is None:
            return
        menu = QMenu(self)
        act_play = menu.addAction("Reproducir")
        act_edit = menu.addAction("Editar nombre / portada" if not playlist.is_favorites else "Cambiar portada")
        act_del = None
        if not playlist.is_favorites:
            act_del = menu.addAction("Eliminar playlist")
        chosen = menu.exec(self.albums_grid.viewport().mapToGlobal(pos))
        if chosen == act_play and playlist.tracks:
            self.queue.set_items(playlist.tracks, start=0)
            self._play_current()
        elif chosen == act_edit:
            self._edit_playlist_dialog(playlist)
        elif act_del is not None and chosen == act_del:
            self._delete_playlist_confirm(playlist)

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

        self._stream_renewed_for_current = False
        self._stream_cover_cache: Dict[str, bytes] = {}
        if track.is_streaming:
            self._play_streaming_track(track, autoplay=autoplay)
            return

        self.engine.load(track.path, autoplay=autoplay)
        self.store.set("last_track_path", track.path)
        self.store.set("last_queue_paths", [t_.path for t_ in self.queue.items if t_.is_local])
        if autoplay:
            self._pending_seek_ms = 0
            self.store.set("last_position_ms", 0)
        info = read_track(track.path, with_cover=True)
        info.ytmusic_id = track.ytmusic_id or info.ytmusic_id
        self._apply_track_metadata_ui(info, info.cover)

    def _play_streaming_track(self, track: TrackInfo, autoplay: bool = True):
        cover_url = track.cover_url or (
            f"https://i.ytimg.com/vi/{track.ytmusic_id}/hqdefault.jpg"
            if track.ytmusic_id
            else ""
        )
        cached_cover = self._stream_cover_cache.get(cover_url) if cover_url else None
        self._apply_track_metadata_ui(track, cached_cover)
        if cover_url and cached_cover is None:
            self._fetch_streaming_cover_async(track.track_id, cover_url)

        self.status.setText(f"Conectando stream: {track.title}...")
        target_id = track.track_id
        source_url = track.share_url or track.path
        force_refresh = self._stream_renewed_for_current

        def _worker():
            try:
                stream_url = stream_resolver.resolve_audio_url(
                    source_url, force_refresh=force_refresh
                )
                self._stream_url_ready.emit(target_id, stream_url, autoplay, "")
            except Exception as error:
                self._stream_url_ready.emit(target_id, "", autoplay, str(error))

        threading.Thread(target=_worker, name="playlist-stream-resolve", daemon=True).start()

    def _fetch_streaming_cover_async(self, track_id: str, cover_url: str) -> None:
        def _worker():
            try:
                import urllib.request

                req = urllib.request.Request(
                    cover_url,
                    headers={"User-Agent": "Mozilla/5.0"},
                )
                with urllib.request.urlopen(req, timeout=8) as resp:
                    raw = resp.read()
                if raw:
                    if len(self._stream_cover_cache) >= 120:
                        self._stream_cover_cache.clear()
                    self._stream_cover_cache[cover_url] = raw
                    self._stream_cover_ready.emit(track_id, raw)
            except Exception:
                pass

        threading.Thread(target=_worker, name="stream-cover-fetch", daemon=True).start()

    def _on_stream_cover_ready(self, track_id: str, cover_bytes: bytes) -> None:
        cur = self.queue.current
        if cur is None or cur.track_id != track_id or not cover_bytes:
            return
        self._current_cover_bytes = cover_bytes
        self._dominant_color = dominant_color_from_bytes(cover_bytes)
        self._set_bar_cover(cover_bytes)
        self.lyrics_view.set_track(cur.path, cur.title, cur.artist, cover_bytes, cur.duration_s)
        self._emit_sidebar_tint()
        self.update()
        if self._mini is not None:
            self._mini.set_track(cur.title, cur.artist, cover_bytes)
        self.track_changed.emit(cur, cover_bytes)

    def _preload_next_streaming_if_needed(self) -> None:
        upcoming = self.queue.upcoming()
        if len(upcoming) > 1:
            nxt = upcoming[1]
            if nxt.is_streaming:
                next_url = nxt.share_url or nxt.path
                threading.Thread(
                    target=stream_resolver.preload_next,
                    args=(next_url,),
                    name="stream-preload-next",
                    daemon=True,
                ).start()

    def _on_stream_url_ready(self, track_id: str, stream_url: str, autoplay: bool, error: str):
        cur = self.queue.current
        if cur is None or cur.track_id != track_id:
            return
        if error or not stream_url:
            if not self._stream_renewed_for_current:
                self._stream_renewed_for_current = True
                stream_resolver.invalidate(cur.share_url or cur.path)
                self._play_streaming_track(cur, autoplay=autoplay)
                return
            self.status.setText(f"Error de streaming: {error}")
            return
        self.status.setText("Streaming sin anuncios")
        self.engine.load(stream_url, autoplay=autoplay)
        self._preload_next_streaming_if_needed()

    def _apply_track_metadata_ui(self, info: TrackInfo, cover_bytes: Optional[bytes]):
        self._current_cover_bytes = cover_bytes
        self._dominant_color = dominant_color_from_bytes(cover_bytes) if cover_bytes else None
        self.lbl_title.setText(info.title)
        self.lbl_artist.setText(" · ".join(x for x in (info.artist, info.album) if x))
        self._set_bar_cover(cover_bytes)
        self.lyrics_view.set_track(info.path, info.title, info.artist, cover_bytes, info.duration_s)
        self._emit_sidebar_tint()
        self.update()
        if self._mini is not None:
            self._mini.set_track(info.title, info.artist, cover_bytes)
            self._mini.set_lyrics_doc(self.lyrics_view._doc)
        self._refresh_queue_view()
        self._refresh_active_markers()
        self._refresh_control_icons()
        self.track_changed.emit(info, cover_bytes)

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
            scale = compute_responsive_scale(self.width(), self.height())
            self._cover_px = scale.cover_px
            self.cover.setFixedSize(scale.cover_px, scale.cover_px)
            self.cover.setIconSize(QSize(scale.cover_px, scale.cover_px))
            self.cover.setStyleSheet("QPushButton{border:none;border-radius:6px;background:rgba(255,255,255,0.06);padding:0;}")
            self.lbl_title.setFont(QFont("Segoe UI", scale.body_pt, QFont.Weight.Bold))
            self.lbl_artist.setFont(QFont("Segoe UI", scale.small_pt))
            self.lbl_title.setAlignment(Qt.AlignmentFlag.AlignLeft)
            self.lbl_artist.setAlignment(Qt.AlignmentFlag.AlignLeft)
            bar.addWidget(self.cover)
            bar.addWidget(self._meta_widget, 1)
            bar.addWidget(self._center_widget, 2)
            bar.addWidget(self._right_widget, 1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.seek.setMinimumWidth(140)
            self.seek.setMaximumWidth(16777215)
            self._seek_row.setStretch(0, 0)
            self._seek_row.setStretch(2, 1)
            self._seek_row.setStretch(4, 0)

        self._bar_normal.setVisible(not lyrics)
        self._bar_lyrics.setVisible(lyrics)
        self._set_bar_cover(self._current_cover_bytes)
        self._apply_responsive_scale(self.width(), self.height())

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
        stream_resolver.cleanup_temp_files()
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
        new_shuffle = not self.queue.shuffle
        self.queue.set_shuffle(new_shuffle)
        self.store.set("shuffle", self.queue.shuffle)
        if not new_shuffle and self.queue.current is not None and not self.queue.current.is_streaming:
            # Al quitar aleatorio, la cola refleja TODAS las canciones en el orden actual
            self._rebuild_queue_from_library_order()
        self._refresh_queue_view()
        self._refresh_control_icons()

    def cycle_repeat(self):
        mode = self.queue.cycle_repeat()
        self.store.set("repeat_mode", mode)
        self._refresh_control_icons()

    def _on_volume_slider(self, value: int):
        clamped = max(0, min(100, int(value)))
        self.engine.set_volume(clamped / 100.0)
        self.store.set("volume", clamped)
        if self._mini is not None:
            self._mini.set_favorite(is_fav)
            self._mini.set_state(self.engine.is_playing, self.queue.shuffle, self.queue.repeat_mode, clamped)

    def clear_queue(self):
        self.engine.release()
        stream_resolver.cleanup_temp_files()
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
        self._refresh_control_icons()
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
            p.fillRect(self.rect(), dom)
            vig = QRadialGradient(w * 0.5, h * 0.45, max(w, h) * 0.72)
            vig.setColorAt(0.0, QColor(0, 0, 0, 0))
            vig.setColorAt(0.7, QColor(dom.darker(135).red(), dom.darker(135).green(), dom.darker(135).blue(), 90))
            vig.setColorAt(1.0, QColor(app_bg.red(), app_bg.green(), app_bg.blue(), 190))
            p.fillRect(self.rect(), vig)
        else:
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
            self._mini.favorite_clicked.connect(self._toggle_current_favorite)
            self._mini.seek_requested.connect(self.engine.seek)
            self._mini.volume_changed.connect(self.volume.setValue)
            self._mini.restore_requested.connect(self._restore_from_mini)
            self._mini.geometry_changed.connect(self._save_mini_geometry)
            self._mini.context_menu_requested.connect(
                lambda pos: self._open_current_track_menu(
                    pos, MenuSource.MINI_PLAYER, anchor_window=self._mini
                )
            )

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
        cur_t = self.queue.current
        self._mini.set_favorite(bool(cur_t is not None and self.favorites_service.contiene(cur_t)))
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

    def _on_position(self, ms: int):
        if not self._seeking and not self.seek.is_dragging:
            self.seek.setValue(ms)
            self.lbl_pos.setText(_fmt(ms))
        self.lyrics_view.update_position(ms)
        if self._mini is not None and self._mini.isVisible():
            self._mini.set_position(ms, self.engine.duration_ms())
            self._mini.update_lyrics(ms + self.lyrics_view._live_offset_ms)
        sec = int(ms // 5000)
        if self.queue.current is not None and self.queue.current.is_local and sec != self._last_saved_pos_s:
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
        pos = max(self.seek.minimum(), min(self.seek.maximum(), self.seek.value()))
        self.engine.seek(pos)
        self.seeked.emit(pos)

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
        if self.queue.current is not None and self.queue.current.is_local:
            self.store.set("last_position_ms", int(self.engine.position_ms()))
        for w in list(self._workers):
            w.cancel()
        self._thumb_worker.stop()
        if self._mini is not None:
            self._mini.close()
        stream_resolver.cleanup_temp_files()
        self.engine.shutdown()