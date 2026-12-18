"""Diálogo para listar, importar y exportar playlists de YouTube Music."""

import threading
from typing import Dict, List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from meisplayer.integrations.youtube_auth import YouTubeAuthService
from meisplayer.ui.icons import theme_color


class YouTubePlaylistsDialog(QDialog):
    """Lista las playlists de la cuenta de YT Music y permite importarlas/exportarlas."""

    _playlists_loaded = Signal(list, str)
    _import_progress = Signal(str)
    _import_finished = Signal(int, str)

    def __init__(
        self,
        auth_service: YouTubeAuthService,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.auth_service = auth_service
        self.setWindowTitle("Importar / exportar playlists de YouTube Music")
        self.resize(560, 520)

        self._checkboxes: Dict[str, QCheckBox] = {}
        self._playlists_loaded.connect(self._on_playlists_loaded)
        self._import_progress.connect(self._on_import_progress)
        self._import_finished.connect(self._on_import_finished)

        self._build_ui()
        self._load_playlists()

    def _build_ui(self) -> None:
        fg = theme_color("foreground", "#ffffff")
        secondary = theme_color("secondary", "#b0a4bd")
        accent = theme_color("accent", "#e879b9")
        accent_fg = theme_color("accent_foreground", "#141414")
        border = theme_color("outline", "#3a2d47")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        title = QLabel("Mis playlists de YouTube Music")
        title.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {accent}; background: transparent;")
        layout.addWidget(title)

        self.lbl_status = QLabel("Cargando playlists de tu cuenta...")
        self.lbl_status.setStyleSheet(f"color: {secondary}; background: transparent;")
        layout.addWidget(self.lbl_status)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setStyleSheet(
            f"QScrollArea {{ background: transparent; border: 1px solid {border}; border-radius: 8px; }}"
        )

        self._container = QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._list_layout = QVBoxLayout(self._container)
        self._list_layout.setContentsMargins(10, 10, 10, 10)
        self._list_layout.setSpacing(8)
        self._list_layout.addStretch(1)
        self.scroll.setWidget(self._container)
        layout.addWidget(self.scroll, 1)

        btn_row = QHBoxLayout()
        self.btn_export = QPushButton("Exportar importadas (.json)")
        self.btn_export.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export.clicked.connect(self._export_imported)
        btn_row.addWidget(self.btn_export)

        btn_row.addStretch(1)

        self.btn_close = QPushButton("Cerrar")
        self.btn_close.clicked.connect(self.accept)
        btn_row.addWidget(self.btn_close)

        self.btn_import = QPushButton("Importar seleccionadas")
        self.btn_import.setEnabled(False)
        self.btn_import.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_import.setStyleSheet(
            f"QPushButton {{ background: {accent}; color: {accent_fg}; "
            "border: none; border-radius: 6px; padding: 6px 14px; font-weight: 700; }"
            "QPushButton:disabled { opacity: 0.45; }"
        )
        self.btn_import.clicked.connect(self._start_import)
        btn_row.addWidget(self.btn_import)
        layout.addLayout(btn_row)

        lbl_info = QLabel(
            "Las playlists importadas se guardan localmente (nombre, portada y canciones) "
            "y quedan listas para el gestor de playlists."
        )
        lbl_info.setWordWrap(True)
        lbl_info.setStyleSheet(f"color: {fg}; font-size: 8.5pt; opacity: 0.75; background: transparent;")
        layout.addWidget(lbl_info)

    def _load_playlists(self) -> None:
        threading.Thread(
            target=self._load_worker,
            name="ytmusic-list-playlists",
            daemon=True,
        ).start()

    def _load_worker(self) -> None:
        try:
            items = self.auth_service.list_user_playlists()
            self._playlists_loaded.emit(items, "")
        except Exception as error:
            self._playlists_loaded.emit([], str(error))

    def _on_playlists_loaded(self, items: list, error: str) -> None:
        if error:
            self.lbl_status.setText(f"No se pudieron cargar las playlists: {error}")
            return

        if not items:
            self.lbl_status.setText("No se encontraron playlists en tu cuenta de YouTube Music.")
            return

        self.lbl_status.setText(
            f"Se encontraron {len(items)} playlist(s). Marca las que deseas importar:"
        )
        fg = theme_color("foreground", "#ffffff")
        secondary = theme_color("secondary", "#b0a4bd")

        for pl in items:
            pl_id = pl["playlist_id"]
            count_text = f" ({pl['count']} canciones)" if pl.get("count") else ""
            cb = QCheckBox(f"{pl['title']}{count_text}", self._container)
            cb.setStyleSheet(f"QCheckBox {{ color: {fg}; background: transparent; }}")
            self._checkboxes[pl_id] = cb
            self._list_layout.insertWidget(self._list_layout.count() - 1, cb)

        existing = len(self.auth_service.playlist_store.load_all())
        if existing:
            lbl_existing = QLabel(
                f"Actualmente tienes {existing} playlist(s) importada(s) localmente.",
                self._container,
            )
            lbl_existing.setStyleSheet(
                f"color: {secondary}; font-size: 8.5pt; background: transparent;"
            )
            self._list_layout.insertWidget(self._list_layout.count() - 1, lbl_existing)

        self.btn_import.setEnabled(True)

    def _start_import(self) -> None:
        selected_ids = [
            pl_id for pl_id, cb in self._checkboxes.items() if cb.isChecked()
        ]
        if not selected_ids:
            QMessageBox.information(
                self,
                "Sin selección",
                "Selecciona al menos una playlist para importar.",
            )
            return

        self.btn_import.setEnabled(False)
        self.btn_export.setEnabled(False)
        self.lbl_status.setText("Importando playlists seleccionadas...")

        threading.Thread(
            target=self._import_worker,
            args=(selected_ids,),
            name="ytmusic-import-playlists",
            daemon=True,
        ).start()

    def _import_worker(self, playlist_ids: List[str]) -> None:
        imported = 0
        errors: List[str] = []
        total = len(playlist_ids)
        for idx, pl_id in enumerate(playlist_ids, start=1):
            self._import_progress.emit(f"Importando playlist {idx}/{total}...")
            try:
                self.auth_service.fetch_and_import_playlist(pl_id)
                imported += 1
            except Exception as error:
                errors.append(str(error))
        self._import_finished.emit(imported, "; ".join(errors))

    def _on_import_progress(self, msg: str) -> None:
        self.lbl_status.setText(msg)

    def _on_import_finished(self, imported: int, error: str) -> None:
        self.btn_import.setEnabled(True)
        self.btn_export.setEnabled(True)
        if error:
            self.lbl_status.setText(
                f"Se importaron {imported} playlist(s) con avisos: {error}"
            )
            QMessageBox.warning(
                self,
                "Importación parcial",
                f"Se importaron {imported} playlist(s).\nErrores: {error}",
            )
        else:
            self.lbl_status.setText(
                f"Importación completada: {imported} playlist(s) guardada(s) localmente."
            )
            QMessageBox.information(
                self,
                "Importación completada",
                f"Se importaron {imported} playlist(s) a MeisPlayer.",
            )

    def _export_imported(self) -> None:
        saved = self.auth_service.playlist_store.load_all()
        if not saved:
            QMessageBox.information(
                self,
                "Sin playlists importadas",
                "Primero importa al menos una playlist de YouTube Music.",
            )
            return
        dest, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar playlists de YouTube Music",
            "meisplayer_ytmusic_playlists.json",
            "JSON (*.json)",
        )
        if not dest:
            return
        try:
            count = self.auth_service.playlist_store.export_to_file(dest)
            QMessageBox.information(
                self,
                "Exportación completada",
                f"Se exportaron {count} playlist(s) a:\n{dest}",
            )
        except OSError as error:
            QMessageBox.critical(
                self,
                "Error al exportar",
                f"No se pudo guardar el archivo: {error}",
            )