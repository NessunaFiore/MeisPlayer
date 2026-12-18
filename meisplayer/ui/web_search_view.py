"""Vista de Búsqueda web (YouTube Music) con previsualización independiente."""

import re
import threading
from typing import Dict, List, Optional

from PySide6.QtCore import QObject, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QFont, QPainter, QPainterPath, QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaDevices, QMediaPlayer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)
from Downloader import FORMATOS_SOPORTADOS, guardar_ultimo_formato, obtener_ultimo_formato
from meisplayer.ui.widgets.safe_controls import SafeComboBox
import yt_dlp

from meisplayer.integrations.youtube_auth import youtube_auth_service
from meisplayer.ui.icons import make_player_icon, theme_color
from ui.styles import cargar_pixmap, descargar_caratula


class WebPreviewPlayer(QObject):
    """
    Reproductor aislado para previsualizar resultados de búsqueda web.

    - No modifica la cola del reproductor principal.
    - No guarda archivos en la biblioteca ni en disco.
    - Pausa temporalmente el reproductor principal mientras suena la previa.
    """

    preview_state_changed = Signal(str, str)  # (video_id, "loading"|"playing"|"stopped"|"error")
    preview_error = Signal(str)
    _stream_resolved = Signal(str, str, str)  # (video_id, stream_url, error)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._main_player_page = None
        self._active_video_id: str = ""
        self._url_cache: Dict[str, str] = {}
        self._request_token = 0

        device = QMediaDevices.defaultAudioOutput()
        self._audio = QAudioOutput(device, self) if not device.isNull() else QAudioOutput(self)
        self._audio.setVolume(0.75)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio)
        self._player.mediaStatusChanged.connect(self._on_media_status)
        self._player.errorOccurred.connect(self._on_media_error)
        self._stream_resolved.connect(self._on_stream_resolved)

    def selected_format(self) -> str:
        return str(self.format_combo.currentData() or "mp3").lower()

    def set_download_progress(
        self,
        title: str,
        percent: int,
        speed_str: str = "",
        status_text: str = "",
        is_error: bool = False,
    ) -> None:
        self._dl_panel.setVisible(True)
        self._lbl_dl_title.setText(title)
        pct = max(0, min(100, int(percent)))
        self._dl_bar.setValue(pct)
        parts = [p for p in (status_text, f"{pct}%" if not is_error else "", speed_str) if p]
        self._lbl_dl_meta.setText(" · ".join(parts))
        col = theme_color("error", "#f06483") if is_error else theme_color("secondary", "#b0a4bd")
        self._lbl_dl_meta.setStyleSheet(f"color: {col}; background: transparent;")

    def bind_main_player(self, player_page) -> None:
        self._main_player_page = player_page

    @property
    def active_video_id(self) -> str:
        return self._active_video_id

    def toggle_preview(self, video_id: str) -> None:
        if not video_id:
            return
        if self._active_video_id == video_id:
            self.stop()
            return

        self.stop()
        self._pause_main_player()
        self._active_video_id = video_id
        self._request_token += 1
        token = self._request_token
        self.preview_state_changed.emit(video_id, "loading")

        cached = self._url_cache.get(video_id)
        if cached:
            self._start_stream(video_id, cached)
            return

        threading.Thread(
            target=self._resolve_stream_worker,
            args=(token, video_id),
            name="web-preview-resolve",
            daemon=True,
        ).start()

    def stop(self) -> None:
        self._request_token += 1
        prev_id = self._active_video_id
        self._active_video_id = ""
        self._player.stop()
        self._player.setSource(QUrl())
        if prev_id:
            self.preview_state_changed.emit(prev_id, "stopped")

    def _pause_main_player(self) -> None:
        page = self._main_player_page
        if page is None:
            return
        engine = getattr(page, "engine", None)
        if engine is not None and engine.is_playing:
            engine.pause()

    def _resolve_stream_worker(self, token: int, video_id: str) -> None:
        url = f"https://music.youtube.com/watch?v={video_id}"
        try:
            with youtube_auth_service.ytdlp_cookiefile() as cookiefile:
                opts = {
                    "format": "bestaudio/best",
                    "quiet": True,
                    "no_warnings": True,
                    "noplaylist": True,
                    "skip_download": True,
                }
                if cookiefile:
                    opts["cookiefile"] = cookiefile
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(url, download=False)
            stream_url = (info or {}).get("url") or ""
            if not stream_url:
                raise RuntimeError("No se encontró un flujo de audio para previsualizar.")
            if token == self._request_token:
                self._stream_resolved.emit(video_id, stream_url, "")
        except Exception as error:
            youtube_auth_service.notify_possible_expiration(str(error))
            if token == self._request_token:
                self._stream_resolved.emit(video_id, "", str(error))

    def _on_stream_resolved(self, video_id: str, stream_url: str, error: str) -> None:
        if video_id != self._active_video_id:
            return
        if error or not stream_url:
            self._active_video_id = ""
            self.preview_state_changed.emit(video_id, "error")
            self.preview_error.emit(error or "No se pudo reproducir la previsualización.")
            return
        self._url_cache[video_id] = stream_url
        self._start_stream(video_id, stream_url)

    def _start_stream(self, video_id: str, stream_url: str) -> None:
        self._pause_main_player()
        self._player.setSource(QUrl(stream_url))
        self._player.play()
        self.preview_state_changed.emit(video_id, "playing")

    def _on_media_status(self, status: QMediaPlayer.MediaStatus) -> None:
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.stop()

    def _on_media_error(self, _err, msg: str) -> None:
        if self._active_video_id:
            vid = self._active_video_id
            self._url_cache.pop(vid, None)
            self._active_video_id = ""
            self.preview_state_changed.emit(vid, "error")
            self.preview_error.emit(msg or "Error al reproducir la previsualización.")


class WebResultRow(QFrame):
    """Fila de resultado de búsqueda web con portada, previa, descarga y espacio para '...'."""

    preview_requested = Signal(str)
    download_requested = Signal(dict)
    more_options_requested = Signal(dict, object)

    def __init__(self, item: dict, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.item = item
        self.setObjectName("webResultRow")
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(
            lambda pos: self.more_options_requested.emit(
                self.item, self.mapToGlobal(pos)
            )
        )

        surface = theme_color("surface", theme_color("background", "#1f1626"))
        border = theme_color("outline", "#3a2d47")
        hover = theme_color("hover", "#2d2038")
        fg = theme_color("foreground", "#ffffff")
        secondary = theme_color("secondary", "#b0a4bd")
        accent = theme_color("accent", "#e879b9")
        accent_fg = theme_color("accent_foreground", "#141414")

        self.setStyleSheet(
            f"QFrame#webResultRow {{ background: {surface}; border: 1px solid {border}; border-radius: 8px; }}"
            f"QFrame#webResultRow:hover {{ background: {hover}; }}"
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(10)

        self.lbl_cover = QLabel()
        self.lbl_cover.setFixedSize(48, 48)
        self.lbl_cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_cover.setStyleSheet(
            f"background: {theme_color('field', '#281d31')}; border-radius: 6px;"
        )
        layout.addWidget(self.lbl_cover)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self.lbl_title = QLabel(item.get("name", ""))
        self.lbl_title.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self.lbl_title.setStyleSheet(f"color: {fg}; background: transparent; border: none;")
        self.lbl_artist = QLabel(item.get("artist", ""))
        self.lbl_artist.setStyleSheet(f"color: {secondary}; font-size: 8.5pt; background: transparent; border: none;")
        text_col.addWidget(self.lbl_title)
        text_col.addWidget(self.lbl_artist)
        layout.addLayout(text_col, 1)

        self.lbl_duration = QLabel(item.get("duration_str", ""))
        self.lbl_duration.setStyleSheet(
            f"color: {secondary}; font-size: 8.5pt; background: transparent; border: none;"
        )
        self.lbl_duration.setFixedWidth(48)
        self.lbl_duration.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.lbl_duration)

        self.btn_preview = QPushButton("Previa")
        self.btn_preview.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_preview.setFixedHeight(30)
        self.btn_preview.setIcon(make_player_icon("play", fg, 14))
        self.btn_preview.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {fg}; border: 1px solid {border}; border-radius: 6px; padding: 0 10px; }}"
            f"QPushButton:hover {{ background: {hover}; border-color: {accent}; }}"
        )
        self.btn_preview.clicked.connect(
            lambda: self.preview_requested.emit(self.item.get("ytmusic_id", ""))
        )
        layout.addWidget(self.btn_preview)

        self.btn_download = QPushButton("Descargar")
        self.btn_download.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_download.setFixedHeight(30)
        self.btn_download.setStyleSheet(
            f"QPushButton {{ background: {accent}; color: {accent_fg}; border: none; border-radius: 6px; padding: 0 12px; font-weight: 700; }}"
            "QPushButton:disabled { opacity: 0.55; }"
        )
        self.btn_download.clicked.connect(lambda: self.download_requested.emit(self.item))
        layout.addWidget(self.btn_download)

        self.btn_more = QPushButton("⋯")
        self.btn_more.setObjectName("songMoreButton")
        self.btn_more.setFixedSize(28, 28)
        self.btn_more.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_more.setToolTip("Más opciones")
        self.btn_more.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {secondary}; border: none; border-radius: 14px; font-size: 13pt; }}"
            f"QPushButton:hover {{ background: {hover}; color: {fg}; }}"
        )
        self.btn_more.clicked.connect(
            lambda: self.more_options_requested.emit(
                self.item, self.btn_more.mapToGlobal(self.btn_more.rect().bottomLeft())
            )
        )
        layout.addWidget(self.btn_more)

    def set_cover(self, pixmap: QPixmap) -> None:
        if pixmap.isNull():
            return
        out = QPixmap(48, 48)
        out.fill(Qt.GlobalColor.transparent)
        painter = QPainter(out)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, 48, 48, 6, 6)
        painter.setClipPath(path)
        painter.drawPixmap(0, 0, pixmap)
        painter.end()
        self.lbl_cover.setPixmap(out)

    def set_preview_state(self, state: str) -> None:
        fg = theme_color("foreground", "#ffffff")
        if state == "loading":
            self.btn_preview.setText("Cargando...")
            self.btn_preview.setIcon(make_player_icon("play", fg, 14))
        elif state == "playing":
            self.btn_preview.setText("Detener")
            self.btn_preview.setIcon(make_player_icon("pause", fg, 14))
        else:
            self.btn_preview.setText("Previa")
            self.btn_preview.setIcon(make_player_icon("play", fg, 14))


class WebSearchView(QWidget):
    """Sub-vista 'Búsqueda web' dentro de Descarga."""

    download_song_requested = Signal(dict)
    more_options_requested = Signal(dict, object)
    _results_ready = Signal(int, list, str)
    _cover_ready = Signal(str, str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ytmusic = youtube_auth_service.create_ytmusic_client()
        self._search_token = 0
        self._rows_by_id: Dict[str, WebResultRow] = {}
        self._rows_by_cover: Dict[str, List[WebResultRow]] = {}
        self._pixmaps: Dict[str, QPixmap] = {}
        self.preview_player = WebPreviewPlayer(self)

        self._results_ready.connect(self._on_results_ready)
        self._cover_ready.connect(self._on_cover_ready)
        self.preview_player.preview_state_changed.connect(self._on_preview_state)
        self.preview_player.preview_error.connect(
            lambda msg: self.lbl_status.setText(f"Error en previsualización: {msg}")
        )
        youtube_auth_service.session_changed.connect(self._on_session_changed)

        self._build_ui()

    def _on_session_changed(self, _connected: bool, _msg: str) -> None:
        self._ytmusic = youtube_auth_service.create_ytmusic_client()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Escribe el nombre de una canción o artista (no necesita ser exacto)..."
        )
        self.search_input.returnPressed.connect(self.start_search)
        search_row.addWidget(self.search_input, 1)

        self.btn_search = QPushButton("Buscar")
        self.btn_search.setObjectName("primaryButton")
        self.btn_search.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_search.clicked.connect(self.start_search)
        search_row.addWidget(self.btn_search)

        self.format_combo = SafeComboBox(self)
        for fmt in FORMATOS_SOPORTADOS:
            self.format_combo.addItem(fmt.upper(), fmt)
        saved_fmt = obtener_ultimo_formato()
        idx_fmt = self.format_combo.findData(saved_fmt)
        if idx_fmt >= 0:
            self.format_combo.setCurrentIndex(idx_fmt)
        self.format_combo.setFixedWidth(84)
        self.format_combo.currentIndexChanged.connect(
            lambda: guardar_ultimo_formato(self.selected_format())
        )
        search_row.addWidget(self.format_combo)

        self.btn_stop_preview = QPushButton("Detener previa")
        self.btn_stop_preview.setVisible(False)
        self.btn_stop_preview.clicked.connect(self.preview_player.stop)
        search_row.addWidget(self.btn_stop_preview)
        layout.addLayout(search_row)

        # Panel de progreso de descarga (%, velocidad, estado y errores)
        self._dl_panel = QFrame(self)
        self._dl_panel.setObjectName("songPanel")
        self._dl_panel.setVisible(False)
        dl_lay = QVBoxLayout(self._dl_panel)
        dl_lay.setContentsMargins(12, 8, 12, 8)
        dl_lay.setSpacing(4)
        dl_top = QHBoxLayout()
        self._lbl_dl_title = QLabel("", self._dl_panel)
        self._lbl_dl_title.setStyleSheet("font-weight: 600; background: transparent;")
        self._lbl_dl_meta = QLabel("", self._dl_panel)
        self._lbl_dl_meta.setStyleSheet(
            f"color: {theme_color('secondary', '#b0a4bd')}; background: transparent;"
        )
        dl_top.addWidget(self._lbl_dl_title, 1)
        dl_top.addWidget(self._lbl_dl_meta)
        dl_lay.addLayout(dl_top)

        self._dl_bar = QProgressBar(self._dl_panel)
        self._dl_bar.setRange(0, 100)
        self._dl_bar.setValue(0)
        self._dl_bar.setTextVisible(False)
        self._dl_bar.setFixedHeight(8)
        accent = theme_color("accent", "#e879b9")
        field = theme_color("field", "#281f33")
        self._dl_bar.setStyleSheet(
            f"QProgressBar{{background:{field};border:none;border-radius:4px;}}"
            f"QProgressBar::chunk{{background:{accent};border-radius:4px;}}"
        )
        dl_lay.addWidget(self._dl_bar)
        layout.addWidget(self._dl_panel)

        self.lbl_status = QLabel("Busca canciones en YouTube Music para escuchar una previa y descargarlas.")
        self.lbl_status.setStyleSheet(
            f"color: {theme_color('secondary', '#b0a4bd')}; background: transparent;"
        )
        layout.addWidget(self.lbl_status)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}")

        self._container = QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._list_layout = QVBoxLayout(self._container)
        self._list_layout.setContentsMargins(0, 0, 4, 0)
        self._list_layout.setSpacing(6)
        self._list_layout.addStretch(1)
        self.scroll.setWidget(self._container)
        layout.addWidget(self.scroll, 1)

    def selected_format(self) -> str:
        return str(self.format_combo.currentData() or "mp3").lower()

    def set_download_progress(
        self,
        title: str,
        percent: int,
        speed_str: str = "",
        status_text: str = "",
        is_error: bool = False,
    ) -> None:
        self._dl_panel.setVisible(True)
        self._lbl_dl_title.setText(title)
        pct = max(0, min(100, int(percent)))
        self._dl_bar.setValue(pct)
        parts = [p for p in (status_text, f"{pct}%" if not is_error else "", speed_str) if p]
        self._lbl_dl_meta.setText(" · ".join(parts))
        col = theme_color("error", "#f06483") if is_error else theme_color("secondary", "#b0a4bd")
        self._lbl_dl_meta.setStyleSheet(f"color: {col}; background: transparent;")

    def bind_main_player(self, player_page) -> None:
        self.preview_player.bind_main_player(player_page)

    def stop_preview(self) -> None:
        self.preview_player.stop()

    def start_search(self) -> None:
        query = self.search_input.text().strip()
        if not query:
            self.lbl_status.setText("Escribe algo para buscar en YouTube Music.")
            return

        self.preview_player.stop()
        self._search_token += 1
        token = self._search_token
        self.btn_search.setEnabled(False)
        self.lbl_status.setText(f"Buscando '{query}' en YouTube Music...")

        threading.Thread(
            target=self._search_worker,
            args=(token, query),
            name="ytmusic-web-search",
            daemon=True,
        ).start()

    def _search_worker(self, token: int, query: str) -> None:
        try:
            raw = self._ytmusic.search(query, filter="songs", limit=25) or []
            parsed = [self._parse_result(item) for item in raw]
            parsed = [item for item in parsed if item is not None]
            if token == self._search_token:
                self._results_ready.emit(token, parsed, "")
        except Exception as error:
            youtube_auth_service.notify_possible_expiration(str(error))
            if token == self._search_token:
                self._results_ready.emit(token, [], str(error))

    @staticmethod
    def _parse_result(item: dict) -> Optional[dict]:
        video_id = item.get("videoId")
        if not video_id:
            return None
        artists = item.get("artists") or []
        artist_str = ", ".join(
            a.get("name", "") if isinstance(a, dict) else str(a)
            for a in artists
            if a
        ) or "Desconocido"
        album_obj = item.get("album") or {}
        album_name = album_obj.get("name", "YouTube Music") if isinstance(album_obj, dict) else "YouTube Music"
        thumbs = item.get("thumbnails") or []
        cover_url = ""
        if thumbs:
            best = max(thumbs, key=lambda t: (t.get("width") or 0) * (t.get("height") or 0))
            cover_url = best.get("url") or ""
            cover_url = re.sub(r"=(?:w\d+-h\d+|s\d+)(?:-[a-zA-Z0-9-]+)?(?=$|[?&#])", "=w240-h240-l90-rj", cover_url, count=1)

        duration_str = item.get("duration") or ""
        duration_s = item.get("duration_seconds") or 0
        return {
            "name": item.get("title") or "Sin título",
            "artist": artist_str,
            "album": album_name,
            "duration_str": duration_str,
            "duration_ms": int(duration_s) * 1000 if duration_s else 0,
            "cover_url": cover_url,
            "ytmusic_id": video_id,
            "url": f"https://music.youtube.com/watch?v={video_id}",
            "origin": "web_search",
        }

    def _clear_rows(self) -> None:
        self._rows_by_id.clear()
        self._rows_by_cover.clear()
        while self._list_layout.count() > 1:
            child = self._list_layout.takeAt(0)
            widget = child.widget()
            if widget is not None:
                widget.deleteLater()

    def _on_results_ready(self, token: int, items: list, error: str) -> None:
        if token != self._search_token:
            return
        self.btn_search.setEnabled(True)
        self._clear_rows()

        if error:
            self.lbl_status.setText(f"No se pudo completar la búsqueda: {error}")
            return

        if not items:
            self.lbl_status.setText("No se encontraron canciones para esa búsqueda.")
            return

        self.lbl_status.setText(f"{len(items)} resultados encontrados en YouTube Music.")
        for item in items:
            row = WebResultRow(item, self._container)
            row.preview_requested.connect(self.preview_player.toggle_preview)
            row.download_requested.connect(self.download_song_requested.emit)
            row.more_options_requested.connect(self.more_options_requested.emit)
            self._list_layout.insertWidget(self._list_layout.count() - 1, row)

            vid = item.get("ytmusic_id", "")
            if vid:
                self._rows_by_id[vid] = row

            cover_url = item.get("cover_url", "")
            if cover_url:
                if cover_url in self._pixmaps:
                    row.set_cover(self._pixmaps[cover_url])
                else:
                    self._rows_by_cover.setdefault(cover_url, []).append(row)
                    descargar_caratula(
                        cover_url,
                        lambda path, u=cover_url: self._cover_ready.emit(u, path or ""),
                    )

    def _on_cover_ready(self, url: str, path: str) -> None:
        if not path:
            return
        pm = cargar_pixmap(path, QSize(48, 48))
        if pm.isNull():
            return
        self._pixmaps[url] = pm
        for row in self._rows_by_cover.pop(url, []):
            try:
                row.set_cover(pm)
            except RuntimeError:
                pass

    def _on_preview_state(self, video_id: str, state: str) -> None:
        row = self._rows_by_id.get(video_id)
        if row is not None:
            try:
                row.set_preview_state(state)
            except RuntimeError:
                pass
        self.btn_stop_preview.setVisible(state in ("loading", "playing"))