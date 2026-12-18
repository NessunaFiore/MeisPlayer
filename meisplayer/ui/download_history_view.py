"""Vista integrada de Historial de descargas dentro de la pestaña Descarga."""

from datetime import datetime
import os
import subprocess
import sys
from typing import Dict, List, Optional

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QFont, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from meisplayer.library.history_service import (
    DownloadHistoryEntry,
    DownloadHistoryService,
)
from meisplayer.ui.icons import theme_color
from ui.styles import cargar_pixmap, descargar_caratula


class HistoryEntryCard(QFrame):
    """Tarjeta de registro del historial de descargas."""

    play_requested = Signal(object)
    show_in_folder_requested = Signal(object)
    redownload_requested = Signal(object)
    remove_requested = Signal(str)
    more_options_requested = Signal(object, object)

    def __init__(
        self,
        entry: DownloadHistoryEntry,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.entry = entry
        self.setObjectName("historyEntryCard")
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(
            lambda pos: self.more_options_requested.emit(
                self.entry, self.mapToGlobal(pos)
            )
        )

        surface = theme_color("surface", theme_color("background", "#1f1626"))
        border = theme_color("outline", "#3a2d47")
        hover = theme_color("hover", "#2d2038")
        fg = theme_color("foreground", "#ffffff")
        secondary = theme_color("secondary", "#b0a4bd")
        accent = theme_color("accent", "#e879b9")
        accent_fg = theme_color("accent_foreground", "#141414")
        err_col = theme_color("error", "#e55353")
        ok_col = theme_color("success", "#4caf50")

        self.setStyleSheet(
            f"QFrame#historyEntryCard {{ background: {surface}; border: 1px solid {border}; border-radius: 8px; }}"
            f"QFrame#historyEntryCard:hover {{ background: {hover}; }}"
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

        info_col = QVBoxLayout()
        info_col.setSpacing(2)

        lbl_title = QLabel(entry.title)
        lbl_title.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        lbl_title.setStyleSheet(f"color: {fg}; background: transparent; border: none;")
        info_col.addWidget(lbl_title)

        date_str = self._format_date(entry.downloaded_at)
        meta_parts = [entry.artist]
        if entry.audio_format and entry.audio_format != "-":
            meta_parts.append(entry.audio_format)
        if date_str:
            meta_parts.append(date_str)
        lbl_meta = QLabel(" · ".join(p for p in meta_parts if p))
        lbl_meta.setStyleSheet(f"color: {secondary}; font-size: 8.5pt; background: transparent; border: none;")
        info_col.addWidget(lbl_meta)
        layout.addLayout(info_col, 1)

        eff_status = entry.effective_status
        if eff_status == "completed":
            badge_text = "Completada"
            badge_color = ok_col
        elif eff_status == "missing":
            badge_text = "Archivo no encontrado"
            badge_color = err_col
        else:
            badge_text = "Fallida"
            badge_color = err_col

        lbl_status = QLabel(badge_text)
        lbl_status.setStyleSheet(
            f"color: {badge_color}; font-size: 8pt; font-weight: 700; "
            f"background: transparent; border: 1px solid {badge_color}; "
            "border-radius: 5px; padding: 2px 7px;"
        )
        if entry.error_reason:
            lbl_status.setToolTip(entry.error_reason)
        layout.addWidget(lbl_status)

        btn_css = (
            f"QPushButton {{ background: transparent; color: {fg}; "
            f"border: 1px solid {border}; border-radius: 6px; padding: 4px 9px; }}"
            f"QPushButton:hover {{ background: {hover}; border-color: {accent}; }}"
            "QPushButton:disabled { opacity: 0.4; }"
        )

        has_local_file = bool(entry.file_path and os.path.isfile(entry.file_path))

        btn_play = QPushButton("Reproducir")
        btn_play.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_play.setStyleSheet(btn_css)
        btn_play.setEnabled(has_local_file)
        btn_play.clicked.connect(lambda: self.play_requested.emit(self.entry))
        layout.addWidget(btn_play)

        btn_folder = QPushButton("Carpeta")
        btn_folder.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_folder.setStyleSheet(btn_css)
        btn_folder.setEnabled(has_local_file)
        btn_folder.clicked.connect(lambda: self.show_in_folder_requested.emit(self.entry))
        layout.addWidget(btn_folder)

        btn_redownload = QPushButton("Volver a descargar")
        btn_redownload.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_redownload.setEnabled(bool(entry.source_url))
        btn_redownload.setStyleSheet(
            f"QPushButton {{ background: {accent}; color: {accent_fg}; border: none; border-radius: 6px; padding: 4px 10px; font-weight: 700; }}"
            "QPushButton:disabled { opacity: 0.4; }"
        )
        btn_redownload.clicked.connect(lambda: self.redownload_requested.emit(self.entry))
        layout.addWidget(btn_redownload)

        btn_remove = QPushButton("✕")
        btn_remove.setFixedSize(28, 28)
        btn_remove.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_remove.setToolTip("Eliminar del historial (no borra el archivo)")
        btn_remove.setStyleSheet(btn_css)
        btn_remove.clicked.connect(lambda: self.remove_requested.emit(self.entry.entry_id))
        layout.addWidget(btn_remove)

        # Espacio reservado para el botón "..." (Hito 7)
        self.btn_more = QPushButton("⋯")
        self.btn_more.setFixedSize(28, 28)
        self.btn_more.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_more.setToolTip("Más opciones")
        self.btn_more.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {secondary}; border: none; border-radius: 14px; font-size: 13pt; }}"
            f"QPushButton:hover {{ background: {hover}; color: {fg}; }}"
        )
        self.btn_more.clicked.connect(
            lambda: self.more_options_requested.emit(
                self.entry, self.btn_more.mapToGlobal(self.btn_more.rect().bottomLeft())
            )
        )
        layout.addWidget(self.btn_more)

    @staticmethod
    def _format_date(raw: str) -> str:
        try:
            dt = datetime.fromisoformat(raw)
            return dt.strftime("%d/%m/%Y %H:%M")
        except ValueError:
            return raw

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


class DownloadHistoryView(QWidget):
    """Sub-vista 'Historial' integrada en la pestaña Descarga con carga por tramos."""

    play_file_requested = Signal(str)
    redownload_requested = Signal(object)
    more_options_requested = Signal(object, object)
    _cover_ready = Signal(str, str)

    PAGE_SIZE = 50

    def __init__(
        self,
        service: DownloadHistoryService,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self._filtered: List[DownloadHistoryEntry] = []
        self._rendered_count = 0
        self._cards_by_cover: Dict[str, List[HistoryEntryCard]] = {}
        self._pixmaps: Dict[str, QPixmap] = {}

        self._cover_ready.connect(self._on_cover_ready)
        self.service.changed.connect(self.refresh)

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        # Barra de búsqueda + filtros + orden + limpiar
        filters_row = QHBoxLayout()
        filters_row.setSpacing(8)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Buscar por título, artista o formato...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._apply_filters)
        filters_row.addWidget(self.search_edit, 1)

        self.date_combo = QComboBox()
        self.date_combo.addItem("Todas las fechas", "all")
        self.date_combo.addItem("Hoy", "today")
        self.date_combo.addItem("Últimos 7 días", "7d")
        self.date_combo.addItem("Últimos 30 días", "30d")
        self.date_combo.currentIndexChanged.connect(self._apply_filters)
        filters_row.addWidget(self.date_combo)

        self.artist_combo = QComboBox()
        self.artist_combo.setMinimumWidth(130)
        self.artist_combo.addItem("Todos los artistas", "all")
        self.artist_combo.currentIndexChanged.connect(self._apply_filters)
        filters_row.addWidget(self.artist_combo)

        self.status_combo = QComboBox()
        self.status_combo.addItem("Todos los estados", "all")
        self.status_combo.addItem("Completadas", "completed")
        self.status_combo.addItem("Fallidas", "failed")
        self.status_combo.addItem("Archivo no encontrado", "missing")
        self.status_combo.currentIndexChanged.connect(self._apply_filters)
        filters_row.addWidget(self.status_combo)

        self.sort_combo = QComboBox()
        self.sort_combo.addItem("Más reciente", "newest")
        self.sort_combo.addItem("Más antiguo", "oldest")
        self.sort_combo.addItem("Título A-Z", "title")
        self.sort_combo.currentIndexChanged.connect(self._apply_filters)
        filters_row.addWidget(self.sort_combo)

        self.btn_clear = QPushButton("Limpiar historial")
        self.btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear.clicked.connect(self._confirm_clear)
        filters_row.addWidget(self.btn_clear)
        layout.addLayout(filters_row)

        self.lbl_summary = QLabel("")
        self.lbl_summary.setStyleSheet(
            f"color: {theme_color('secondary', '#b0a4bd')}; background: transparent;"
        )
        layout.addWidget(self.lbl_summary)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}")

        self._container = QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._cards_layout = QVBoxLayout(self._container)
        self._cards_layout.setContentsMargins(0, 0, 4, 0)
        self._cards_layout.setSpacing(6)

        self.btn_load_more = QPushButton("Cargar más registros")
        self.btn_load_more.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_load_more.setVisible(False)
        self.btn_load_more.clicked.connect(self._render_next_chunk)

        self._cards_layout.addWidget(self.btn_load_more, alignment=Qt.AlignmentFlag.AlignCenter)
        self._cards_layout.addStretch(1)
        self.scroll.setWidget(self._container)
        layout.addWidget(self.scroll, 1)

    def refresh(self) -> None:
        current_artist = self.artist_combo.currentData() or "all"
        self.artist_combo.blockSignals(True)
        self.artist_combo.clear()
        self.artist_combo.addItem("Todos los artistas", "all")
        for artist in self.service.available_artists():
            self.artist_combo.addItem(artist, artist)
        idx = self.artist_combo.findData(current_artist)
        self.artist_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.artist_combo.blockSignals(False)
        self._apply_filters()

    def _apply_filters(self) -> None:
        self._filtered = self.service.query(
            search_text=self.search_edit.text(),
            date_filter=self.date_combo.currentData() or "all",
            artist_filter=self.artist_combo.currentData() or "all",
            status_filter=self.status_combo.currentData() or "all",
            sort_by=self.sort_combo.currentData() or "newest",
        )
        self._clear_cards()
        self._rendered_count = 0
        total = len(self._filtered)
        self.lbl_summary.setText(
            "No hay descargas registradas."
            if total == 0
            else f"{total} descarga(s) en el historial."
        )
        self._render_next_chunk()

    def _clear_cards(self) -> None:
        self._cards_by_cover.clear()
        # Conserva los dos últimos elementos: btn_load_more y stretch.
        while self._cards_layout.count() > 2:
            item = self._cards_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _render_next_chunk(self) -> None:
        end = min(len(self._filtered), self._rendered_count + self.PAGE_SIZE)
        for entry in self._filtered[self._rendered_count:end]:
            card = HistoryEntryCard(entry, self._container)
            card.play_requested.connect(self._on_play_entry)
            card.show_in_folder_requested.connect(self._on_show_in_folder)
            card.redownload_requested.connect(self.redownload_requested.emit)
            card.remove_requested.connect(self.service.remove_entry)
            card.more_options_requested.connect(self.more_options_requested.emit)
            insert_pos = self._cards_layout.count() - 2
            self._cards_layout.insertWidget(insert_pos, card)

            if entry.cover_url:
                if entry.cover_url in self._pixmaps:
                    card.set_cover(self._pixmaps[entry.cover_url])
                else:
                    self._cards_by_cover.setdefault(entry.cover_url, []).append(card)
                    descargar_caratula(
                        entry.cover_url,
                        lambda path, u=entry.cover_url: self._cover_ready.emit(u, path or ""),
                    )

        self._rendered_count = end
        remaining = len(self._filtered) - self._rendered_count
        self.btn_load_more.setVisible(remaining > 0)
        if remaining > 0:
            self.btn_load_more.setText(f"Cargar más ({remaining} restantes)")

    def _on_cover_ready(self, url: str, path: str) -> None:
        if not path:
            return
        pm = cargar_pixmap(path, QSize(48, 48))
        if pm.isNull():
            return
        self._pixmaps[url] = pm
        for card in self._cards_by_cover.pop(url, []):
            try:
                card.set_cover(pm)
            except RuntimeError:
                pass

    def _on_play_entry(self, entry: DownloadHistoryEntry) -> None:
        if entry.file_path and os.path.isfile(entry.file_path):
            self.play_file_requested.emit(entry.file_path)
        else:
            QMessageBox.information(
                self,
                "Archivo no encontrado",
                "El archivo ya no existe en disco. Puedes usar 'Volver a descargar'.",
            )
            self.refresh()

    def _on_show_in_folder(self, entry: DownloadHistoryEntry) -> None:
        if not entry.file_path or not os.path.isfile(entry.file_path):
            QMessageBox.information(
                self,
                "Archivo no encontrado",
                "El archivo ya no existe en la carpeta original.",
            )
            self.refresh()
            return
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(entry.file_path)])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(entry.file_path)])

    def _confirm_clear(self) -> None:
        if not self.service.entries:
            return
        answer = QMessageBox.question(
            self,
            "Limpiar historial",
            "¿Seguro que deseas vaciar todo el historial de descargas?\n"
            "Los archivos descargados en tu disco NO se borrarán.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.service.clear_all()