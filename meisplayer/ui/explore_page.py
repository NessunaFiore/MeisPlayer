"""Pestaña 'Explorar' de streaming sin anuncios ni descargas."""

import threading
from typing import Dict, List, Optional

from PySide6.QtCore import QEasingCurve, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from meisplayer.library.tags import TrackInfo
from meisplayer.streaming.base import StreamingSection, StreamingTrack
from meisplayer.streaming.registry import provider_registry
from meisplayer.ui.icons import make_player_icon, theme_color
from meisplayer.ui.theme.palette import live_theme_bus
from meisplayer.ui.theme.responsive_layout import compute_responsive_scale
from ui.styles import cargar_pixmap, descargar_caratula


class _SkeletonCard(QFrame):
    """Tarjeta esqueleto con pulso animado mientras cargan recomendaciones o portadas."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(166, 212)
        self._pulse = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1100)
        self._anim.setStartValue(0.0)
        self._anim.setKeyValueAt(0.5, 1.0)
        self._anim.setEndValue(0.0)
        self._anim.setLoopCount(-1)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._anim.valueChanged.connect(self._on_pulse)
        self._anim.start()

    def _on_pulse(self, value) -> None:
        self._pulse = float(value)
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        base = QColor(theme_color("surface", theme_color("field", "#22182A")))
        outline = QColor(theme_color("outline", "#3A2D47"))
        p.setPen(outline)
        p.setBrush(base)
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 10, 10)

        shimmer = QColor(theme_color("foreground", "#FFFFFF"))
        shimmer.setAlpha(int(18 + self._pulse * 26))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(shimmer)
        # Portada placeholder
        p.drawRoundedRect(QRectF(9, 9, 148, 134), 8, 8)
        # Barra de título
        p.drawRoundedRect(QRectF(9, 154, 118, 13), 5, 5)
        # Barra de artista
        p.drawRoundedRect(QRectF(9, 174, 82, 10), 4, 4)
        p.end()


class StreamingTrackCard(QFrame):
    """Tarjeta de canción de streaming con portada, título, artista, duración y botón '...'."""

    play_requested = Signal(object, list, int)  # (StreamingTrack, List[StreamingTrack], index)
    more_options_requested = Signal(object, object)  # (StreamingTrack, QPoint global)

    def __init__(
        self,
        track: StreamingTrack,
        section_tracks: List[StreamingTrack],
        index_in_section: int,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.track = track
        self._section_tracks = list(section_tracks)
        self._index = index_in_section
        self.setObjectName("exploreTrackCard")
        self.setFixedSize(166, 212)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(
            lambda pos: self.more_options_requested.emit(
                self.track, self.mapToGlobal(pos)
            )
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        top_cover = QFrame(self)
        top_cover.setFixedSize(148, 134)
        top_cover.setStyleSheet("background: transparent; border: none;")
        cover_lay = QVBoxLayout(top_cover)
        cover_lay.setContentsMargins(0, 0, 0, 0)
        cover_lay.setSpacing(0)

        self.lbl_cover = QLabel(top_cover)
        self.lbl_cover.setFixedSize(148, 134)
        self.lbl_cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cover_lay.addWidget(self.lbl_cover)

        self.btn_more = QPushButton(top_cover)
        self.btn_more.setIcon(make_player_icon("more", "#FFFFFF", 14))
        self.btn_more.setFixedSize(26, 26)
        self.btn_more.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_more.setToolTip("Más opciones")
        self.btn_more.move(120, 4)
        self.btn_more.clicked.connect(
            lambda: self.more_options_requested.emit(
                self.track,
                self.btn_more.mapToGlobal(self.btn_more.rect().bottomLeft()),
            )
        )
        layout.addWidget(top_cover)

        self.lbl_title = QLabel(track.title, self)
        self.lbl_title.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        self.lbl_title.setStyleSheet("background: transparent; border: none;")
        layout.addWidget(self.lbl_title)

        meta_text = track.artist
        if track.duration_str:
            meta_text = f"{track.artist} · {track.duration_str}" if track.artist else track.duration_str
        self.lbl_artist = QLabel(meta_text, self)
        self.lbl_artist.setStyleSheet("font-size: 8pt; background: transparent; border: none;")
        layout.addWidget(self.lbl_artist)

        self.refresh_theme()

    def refresh_theme(self) -> None:
        surface = theme_color("surface", theme_color("field", "#22182A"))
        hover = theme_color("hover", "#2F223B")
        border = theme_color("outline", "#3A2D47")
        fg = theme_color("foreground", "#FFFFFF")
        secondary = theme_color("secondary", "#B0A4BD")
        field = theme_color("field", "#281F33")

        self.setStyleSheet(
            f"QFrame#exploreTrackCard {{ background-color: {surface}; border: 1px solid {border}; border-radius: 10px; }}"
            f"QFrame#exploreTrackCard:hover {{ background-color: {hover}; border-color: {theme_color('accent', '#E879B9')}; }}"
        )
        self.lbl_cover.setStyleSheet(
            f"background-color: {field}; border-radius: 7px; border: none;"
        )
        self.lbl_title.setStyleSheet(f"color: {fg}; background: transparent; border: none;")
        self.lbl_artist.setStyleSheet(f"color: {secondary}; font-size: 8pt; background: transparent; border: none;")
        self.btn_more.setStyleSheet(
            f"QPushButton {{ background-color: rgba(0, 0, 0, 145); color: #FFFFFF; "
            f"border: 1px solid {border}; border-radius: 13px; font-size: 11pt; padding: 0; }}"
            f"QPushButton:hover {{ background-color: {theme_color('accent', '#E879B9')}; "
            f"color: {theme_color('accent_foreground', '#141414')}; }}"
        )

    def set_cover(self, pixmap: QPixmap) -> None:
        if pixmap.isNull():
            return
        w, h = 148, 134
        scaled = pixmap.scaled(
            w,
            h,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        out = QPixmap(w, h)
        out.fill(Qt.GlobalColor.transparent)
        painter = QPainter(out)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, w, h, 7, 7)
        painter.setClipPath(path)
        painter.drawPixmap(0, 0, scaled)
        painter.end()
        self.lbl_cover.setPixmap(out)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.play_requested.emit(self.track, self._section_tracks, self._index)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and not self.btn_more.geometry().contains(
            event.position().toPoint()
        ):
            # Un clic simple sobre la tarjeta también permite reproducir cómodamente.
            self.play_requested.emit(self.track, self._section_tracks, self._index)
            event.accept()
            return
        super().mousePressEvent(event)


class ExplorePage(QWidget):
    """
    Pestaña 'Explorar' con diseño tipo plataforma de streaming:
    - Buscador superior y selector de proveedor activo.
    - Carruseles horizontales (Inicio recomendado, Mixes, Novedades, Tendencias, Género/Ánimo).
    - Esqueletos de carga y caché ligera de portadas y resultados.
    """

    play_streaming_requested = Signal(object, list, int)  # (TrackInfo, List[TrackInfo], idx)
    more_options_requested = Signal(object, object)  # (TrackInfo, QPoint global)

    _home_loaded = Signal(int, list, str)
    _search_loaded = Signal(int, str, list, str)
    _cover_ready = Signal(str, str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._token = 0
        self._sections_cache: Dict[str, List[StreamingSection]] = {}
        self._search_cache: Dict[str, List[StreamingTrack]] = {}
        self._cover_pixmaps: Dict[str, QPixmap] = {}
        self._cards_by_cover: Dict[str, List[StreamingTrackCard]] = {}
        self._visible_cards: List[StreamingTrackCard] = []
        self._has_loaded_once = False

        self._home_loaded.connect(self._on_home_loaded)
        self._search_loaded.connect(self._on_search_loaded)
        self._cover_ready.connect(self._on_cover_ready)
        provider_registry.providers_changed.connect(self._on_providers_changed)
        live_theme_bus.theme_changed.connect(lambda _tid: self._refresh_theme_styles())

        self._build_ui()
        self._sync_provider_combo()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(12)
        self._root_layout = root

        # Encabezado y buscador superior
        top_row = QHBoxLayout()
        top_row.setSpacing(10)

        self.lbl_title = QLabel("Explorar", self)
        self.lbl_title.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        top_row.addWidget(self.lbl_title)

        self.search_input = QLineEdit(self)
        self.search_input.setPlaceholderText("Buscar canciones, álbumes, artistas...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setFixedHeight(38)
        self.search_input.returnPressed.connect(self.perform_search)
        top_row.addWidget(self.search_input, 1)

        self.btn_search = QPushButton("Buscar", self)
        self.btn_search.setObjectName("primaryButton")
        self.btn_search.setFixedHeight(36)
        self.btn_search.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_search.clicked.connect(self.perform_search)
        top_row.addWidget(self.btn_search)

        self.btn_home = QPushButton("Inicio", self)
        self.btn_home.setFixedHeight(36)
        self.btn_home.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_home.clicked.connect(lambda: self.load_home(force_refresh=False))
        top_row.addWidget(self.btn_home)

        self.btn_refresh = QPushButton(self)
        self.btn_refresh.setFixedSize(36, 36)
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.setToolTip("Refrescar recomendaciones de YouTube")
        self.btn_refresh.clicked.connect(self.refresh_preferences)
        top_row.addWidget(self.btn_refresh)

        self.provider_combo = QComboBox(self)
        self.provider_combo.setMinimumWidth(150)
        self.provider_combo.currentIndexChanged.connect(self._on_provider_combo_changed)
        top_row.addWidget(self.provider_combo)

        root.addLayout(top_row)

        self.lbl_status = QLabel("", self)
        self.lbl_status.setStyleSheet("background: transparent;")
        self.lbl_status.setVisible(False)
        root.addWidget(self.lbl_status)

        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}")

        self._content = QWidget(self.scroll)
        self._content.setStyleSheet("background: transparent;")
        self._sections_layout = QVBoxLayout(self._content)
        self._sections_layout.setContentsMargins(0, 0, 4, 8)
        self._sections_layout.setSpacing(16)
        self._sections_layout.addStretch(1)
        self.scroll.setWidget(self._content)
        root.addWidget(self.scroll, 1)

        self._refresh_theme_styles()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        scale = compute_responsive_scale(event.size().width(), event.size().height())
        self._root_layout.setContentsMargins(
            scale.margin_px,
            max(10, int(scale.margin_px * 0.8)),
            scale.margin_px,
            max(10, int(scale.margin_px * 0.8)),
        )
        self.lbl_title.setFont(QFont("Segoe UI", scale.title_pt + 3, QFont.Weight.Bold))

    def refresh_preferences(self) -> None:
        """Limpia caché de secciones y recarga las preferencias personalizadas de YouTube."""
        self.search_input.clear()
        self._sections_cache.clear()
        self.load_home(force_refresh=True)

    def _refresh_theme_styles(self) -> None:
        accent = theme_color("accent", "#E879B9")
        accent_fg = theme_color("accent_foreground", "#141414")
        secondary = theme_color("secondary", "#B0A4BD")
        fg = theme_color("foreground", "#FFFFFF")
        field = theme_color("field", "#281F33")
        outline = theme_color("outline", "#3A2D47")
        hover = theme_color("hover", "#35172F")

        self.lbl_title.setStyleSheet(f"color: {accent}; background: transparent;")
        self.lbl_status.setStyleSheet(f"color: {secondary}; font-size: 9pt; background: transparent;")
        self.btn_refresh.setIcon(make_player_icon("refresh", fg, 16))
        self.btn_refresh.setStyleSheet(
            f"QPushButton {{ background: {field}; border: 1px solid {outline}; border-radius: 18px; padding: 0; }}"
            f"QPushButton:hover {{ background: {hover}; border-color: {accent}; }}"
        )
        self.search_input.setStyleSheet(
            f"QLineEdit {{ background: {field}; color: {fg}; border: 1px solid {outline}; "
            "border-radius: 19px; padding: 0 16px; font-size: 10pt; }}"
            f"QLineEdit:focus {{ border-color: {accent}; }}"
        )
        chip_css = (
            f"QPushButton {{ background: {field}; color: {fg}; border: 1px solid {outline}; "
            "border-radius: 15px; padding: 0 14px; font-size: 8.8pt; font-weight: 600; }}"
            f"QPushButton:hover {{ background: {hover}; border-color: {accent}; }}"
            f"QPushButton:pressed {{ background: {accent}; color: {accent_fg}; }}"
        )
        for chip in getattr(self, "_mood_buttons", []):
            chip.setStyleSheet(chip_css)
        for card in self._visible_cards:
            try:
                card.refresh_theme()
            except RuntimeError:
                pass

    def _sync_provider_combo(self) -> None:
        self.provider_combo.blockSignals(True)
        self.provider_combo.clear()
        active = provider_registry.active_provider()
        for entry in provider_registry.all_entries():
            if entry.implemented and entry.enabled:
                self.provider_combo.addItem(entry.provider.display_name, entry.provider.provider_id)
        if self.provider_combo.count() == 0:
            self.provider_combo.addItem(active.display_name, active.provider_id)
        idx = self.provider_combo.findData(active.provider_id)
        if idx >= 0:
            self.provider_combo.setCurrentIndex(idx)
        self.provider_combo.setVisible(self.provider_combo.count() > 1)
        self.provider_combo.blockSignals(False)

    def _on_providers_changed(self) -> None:
        self._sync_provider_combo()
        if self.isVisible():
            self.load_home(force_refresh=False)

    def _on_provider_combo_changed(self, index: int) -> None:
        pid = self.provider_combo.itemData(index)
        if pid:
            provider_registry.set_active_provider(pid)
            self.load_home(force_refresh=False)

    def clear_caches(self) -> None:
        self._sections_cache.clear()
        self._search_cache.clear()
        self._cover_pixmaps.clear()

    def ensure_initial_load(self) -> None:
        if not self._has_loaded_once:
            self._has_loaded_once = True
            self.load_home(force_refresh=False)

    def _show_skeletons(self, section_count: int = 2) -> None:
        self._clear_sections()
        for s_idx in range(section_count):
            sec_box = QWidget(self._content)
            sec_box.setStyleSheet("background: transparent;")
            sl = QVBoxLayout(sec_box)
            sl.setContentsMargins(0, 0, 0, 0)
            sl.setSpacing(8)
            lbl = QLabel("Cargando recomendaciones..." if s_idx == 0 else "Cargando secciones...", sec_box)
            lbl.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
            lbl.setStyleSheet(
                f"color: {theme_color('foreground', '#FFFFFF')}; background: transparent;"
            )
            sl.addWidget(lbl)

            row = QHBoxLayout()
            row.setSpacing(10)
            for _ in range(4):
                row.addWidget(_SkeletonCard(sec_box))
            row.addStretch(1)
            sl.addLayout(row)
            self._sections_layout.insertWidget(self._sections_layout.count() - 1, sec_box)

    def _clear_sections(self) -> None:
        self._visible_cards.clear()
        self._cards_by_cover.clear()
        while self._sections_layout.count() > 1:
            child = self._sections_layout.takeAt(0)
            w = child.widget()
            if w is not None:
                w.deleteLater()

    def load_home(self, force_refresh: bool = False) -> None:
        provider = provider_registry.active_provider()
        cache_key = provider.provider_id
        if not force_refresh and cache_key in self._sections_cache:
            self._render_sections(self._sections_cache[cache_key])
            self.lbl_status.setText(f"{provider.display_name} · Streaming sin anuncios")
            return

        self._token += 1
        token = self._token
        self._show_skeletons(section_count=2)
        self.lbl_status.setText(f"Cargando catálogo de {provider.display_name}...")

        from meisplayer.integrations.youtube_auth import youtube_auth_service

        is_auth = youtube_auth_service.is_authenticated()

        def _worker():
            try:
                secs = provider.get_home_sections(authenticated=is_auth)
                self._home_loaded.emit(token, secs, "")
            except Exception as error:
                self._home_loaded.emit(token, [], str(error))

        threading.Thread(target=_worker, name="explore-home-loader", daemon=True).start()

    def _on_home_loaded(self, token: int, sections: list, error: str) -> None:
        if token != self._token:
            return
        provider = provider_registry.active_provider()
        if error:
            self._clear_sections()
            self.lbl_status.setText(f"No se pudo cargar Explorar: {error}")
            self.lbl_status.setVisible(True)
            return
        self.lbl_status.setVisible(False)
        self._sections_cache[provider.provider_id] = sections
        self._render_sections(sections)

    def perform_search(self) -> None:
        query = self.search_input.text().strip()
        if not query:
            self.load_home(force_refresh=False)
            return

        provider = provider_registry.active_provider()
        cache_key = f"{provider.provider_id}:{query.casefold()}"
        if cache_key in self._search_cache:
            sec = StreamingSection(
                section_id="search",
                title=f"Resultados para '{query}'",
                subtitle=provider.display_name,
                tracks=self._search_cache[cache_key],
            )
            self._render_sections([sec])
            return

        self._token += 1
        token = self._token
        self._show_skeletons(section_count=1)
        self.lbl_status.setText(f"Buscando '{query}' en {provider.display_name}...")

        def _worker():
            try:
                res = provider.search_tracks(query, limit=24)
                self._search_loaded.emit(token, query, res, "")
            except Exception as error:
                self._search_loaded.emit(token, query, [], str(error))

        threading.Thread(target=_worker, name="explore-search-loader", daemon=True).start()

    def _on_search_loaded(self, token: int, query: str, tracks: list, error: str) -> None:
        if token != self._token:
            return
        provider = provider_registry.active_provider()
        if error:
            self._clear_sections()
            self.lbl_status.setText(f"Error en búsqueda: {error}")
            return
        cache_key = f"{provider.provider_id}:{query.casefold()}"
        self._search_cache[cache_key] = tracks
        sec = StreamingSection(
            section_id="search",
            title=f"Resultados para '{query}' ({len(tracks)})",
            subtitle=provider.display_name,
            tracks=tracks,
        )
        self._render_sections([sec])
        self.lbl_status.setText(f"{len(tracks)} canción(es) encontradas en {provider.display_name}.")

    def _render_sections(self, sections: List[StreamingSection]) -> None:
        self._clear_sections()
        if not sections:
            empty_lbl = QLabel("No hay canciones disponibles en este momento.", self._content)
            empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_lbl.setStyleSheet(
                f"color: {theme_color('secondary', '#B0A4BD')}; padding: 30px; background: transparent;"
            )
            self._sections_layout.insertWidget(0, empty_lbl)
            return

        fg = theme_color("foreground", "#FFFFFF")
        secondary = theme_color("secondary", "#B0A4BD")

        for sec in sections:
            if not sec.tracks:
                continue
            sec_widget = QWidget(self._content)
            sec_widget.setStyleSheet("background: transparent;")
            sl = QVBoxLayout(sec_widget)
            sl.setContentsMargins(0, 0, 0, 0)
            sl.setSpacing(6)

            header = QHBoxLayout()
            lbl_sec = QLabel(sec.title, sec_widget)
            lbl_sec.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
            lbl_sec.setStyleSheet(f"color: {fg}; background: transparent;")
            header.addWidget(lbl_sec)

            if sec.subtitle:
                lbl_sub = QLabel(sec.subtitle, sec_widget)
                lbl_sub.setStyleSheet(f"color: {secondary}; font-size: 8.5pt; background: transparent;")
                header.addWidget(lbl_sub)

            header.addStretch(1)
            sl.addLayout(header)

            h_scroll = QScrollArea(sec_widget)
            h_scroll.setWidgetResizable(True)
            h_scroll.setFixedHeight(228)
            h_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            h_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            h_scroll.setFrameShape(QFrame.Shape.NoFrame)
            h_scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}")

            nav_btn_css = (
                f"QPushButton {{ background: {theme_color('field', '#281F33')}; color: {fg}; "
                f"border: 1px solid {theme_color('outline', '#3A2D47')}; border-radius: 14px; font-weight: 700; }}"
                f"QPushButton:hover {{ background: {theme_color('hover', '#35172F')}; }}"
            )
            btn_prev_s = QPushButton(sec_widget)
            btn_prev_s.setIcon(make_player_icon("prev", fg, 12))
            btn_prev_s.setFixedSize(28, 28)
            btn_prev_s.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_prev_s.setStyleSheet(nav_btn_css)
            btn_prev_s.clicked.connect(
                lambda _=False, sc=h_scroll: sc.horizontalScrollBar().setValue(
                    sc.horizontalScrollBar().value() - 360
                )
            )
            btn_next_s = QPushButton(sec_widget)
            btn_next_s.setIcon(make_player_icon("next", fg, 12))
            btn_next_s.setFixedSize(28, 28)
            btn_next_s.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_next_s.setStyleSheet(nav_btn_css)
            btn_next_s.clicked.connect(
                lambda _=False, sc=h_scroll: sc.horizontalScrollBar().setValue(
                    sc.horizontalScrollBar().value() + 360
                )
            )
            header.addWidget(btn_prev_s)
            header.addWidget(btn_next_s)

            h_container = QWidget(h_scroll)
            h_container.setStyleSheet("background: transparent;")
            h_layout = QHBoxLayout(h_container)
            h_layout.setContentsMargins(0, 2, 0, 6)
            h_layout.setSpacing(10)

            for idx, st_track in enumerate(sec.tracks):
                card = StreamingTrackCard(st_track, sec.tracks, idx, h_container)
                card.play_requested.connect(self._on_card_play)
                card.more_options_requested.connect(self._on_card_more)
                h_layout.addWidget(card)
                self._visible_cards.append(card)

                if st_track.cover_url:
                    if st_track.cover_url in self._cover_pixmaps:
                        card.set_cover(self._cover_pixmaps[st_track.cover_url])
                    else:
                        self._cards_by_cover.setdefault(st_track.cover_url, []).append(card)
                        descargar_caratula(
                            st_track.cover_url,
                            lambda path, u=st_track.cover_url: self._cover_ready.emit(u, path or ""),
                        )

            h_layout.addStretch(1)
            h_scroll.setWidget(h_container)
            sl.addWidget(h_scroll)
            self._sections_layout.insertWidget(self._sections_layout.count() - 1, sec_widget)

    def _on_cover_ready(self, url: str, path: str) -> None:
        if not path:
            return
        pm = cargar_pixmap(path, QSize(148, 134))
        if pm.isNull():
            return
        self._cover_pixmaps[url] = pm
        for card in self._cards_by_cover.pop(url, []):
            try:
                card.set_cover(pm)
            except RuntimeError:
                pass

    def _on_card_play(
        self,
        st_track: StreamingTrack,
        section_tracks: List[StreamingTrack],
        index: int,
    ) -> None:
        info_list = [t.to_track_info() for t in section_tracks]
        current_info = info_list[index] if 0 <= index < len(info_list) else st_track.to_track_info()
        self.play_streaming_requested.emit(current_info, info_list, index)

    def _on_card_more(self, st_track: StreamingTrack, global_pos) -> None:
        self.more_options_requested.emit(st_track.to_track_info(), global_pos)