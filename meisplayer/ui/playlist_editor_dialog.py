"""Diálogo para crear o editar una playlist (nombre y portada cuadrada local)."""

import os
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from meisplayer.library.playlist_service import FAVORITES_PLAYLIST_NAME, Playlist
from meisplayer.ui.icons import theme_color


class PlaylistEditorDialog(QDialog):
    """Permite crear una playlist nueva o editar el nombre y portada de una existente."""

    PREVIEW_SIZE = 150

    def __init__(
        self,
        playlist: Optional[Playlist] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._playlist = playlist
        self._selected_image_path: Optional[str] = None
        self._remove_cover = False

        is_edit = playlist is not None
        self.setWindowTitle("Editar playlist" if is_edit else "Nueva playlist")
        self.setMinimumSize(460, 350)

        self._build_ui()
        if playlist is not None:
            self.name_edit.setText(playlist.name)
            if playlist.is_favorites:
                self.name_edit.setEnabled(False)
            if playlist.cover_path and os.path.isfile(playlist.cover_path):
                self._set_preview_from_file(playlist.cover_path)

    @property
    def playlist_name(self) -> str:
        return self.name_edit.text().strip()

    @property
    def selected_cover_path(self) -> Optional[str]:
        return self._selected_image_path

    @property
    def should_remove_cover(self) -> bool:
        return self._remove_cover

    def _build_ui(self) -> None:
        bg = theme_color("background", "#1b0b1c")
        fg = theme_color("foreground", "#ffffff")
        secondary = theme_color("secondary", "#b0a4bd")
        accent = theme_color("accent", "#e879b9")
        accent_fg = theme_color("accent_foreground", "#141414")
        border = theme_color("outline", "#3a2d47")
        field = theme_color("field", "#281f33")
        hover = theme_color("hover", "#35172f")

        self.setStyleSheet(f"QDialog {{ background-color: {bg}; color: {fg}; }}")
        sec_btn_css = (
            f"QPushButton {{ background: {field}; color: {fg}; border: 1px solid {border}; "
            "border-radius: 6px; padding: 6px 12px; font-weight: 600; }}"
            f"QPushButton:hover {{ background: {hover}; }}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        title = QLabel(
            "Editar playlist" if self._playlist is not None else "Crear nueva playlist"
        )
        title.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {accent}; background: transparent;")
        layout.addWidget(title)

        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        self.lbl_preview = QLabel("Sin portada")
        self.lbl_preview.setFixedSize(self.PREVIEW_SIZE, self.PREVIEW_SIZE)
        self.lbl_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview.setStyleSheet(
            f"background: {field}; color: {secondary}; "
            f"border: 1px solid {border}; border-radius: 10px;"
        )
        top_row.addWidget(self.lbl_preview)

        right_col = QVBoxLayout()
        right_col.setSpacing(8)

        lbl_name = QLabel("Nombre de la playlist:")
        lbl_name.setStyleSheet(f"color: {fg}; background: transparent;")
        right_col.addWidget(lbl_name)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Ej. Favoritas de viaje")
        self.name_edit.setFixedHeight(34)
        self.name_edit.setStyleSheet(
            f"QLineEdit {{ background: {field}; color: {fg}; "
            f"border: 1px solid {border}; border-radius: 6px; padding: 0 10px; }}"
        )
        right_col.addWidget(self.name_edit)

        self.btn_pick_cover = QPushButton("Elegir portada...")
        self.btn_pick_cover.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pick_cover.setStyleSheet(sec_btn_css)
        self.btn_pick_cover.clicked.connect(self._pick_cover)
        right_col.addWidget(self.btn_pick_cover)

        self.btn_clear_cover = QPushButton("Quitar portada")
        self.btn_clear_cover.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_cover.setStyleSheet(sec_btn_css)
        self.btn_clear_cover.clicked.connect(self._clear_cover)
        right_col.addWidget(self.btn_clear_cover)

        lbl_hint = QLabel("La imagen se recortará automáticamente en formato cuadrado.")
        lbl_hint.setWordWrap(True)
        lbl_hint.setStyleSheet(
            f"color: {secondary}; font-size: 8pt; background: transparent;"
        )
        right_col.addWidget(lbl_hint)
        right_col.addStretch(1)

        top_row.addLayout(right_col, 1)
        layout.addLayout(top_row, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)

        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.setStyleSheet(sec_btn_css)
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        btn_save = QPushButton("Guardar")
        btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_save.setStyleSheet(
            f"QPushButton {{ background: {accent}; color: {accent_fg}; "
            "border: none; border-radius: 6px; padding: 6px 16px; font-weight: 700; }"
        )
        btn_save.clicked.connect(self._validate_and_accept)
        btn_row.addWidget(btn_save)
        layout.addLayout(btn_row)

    def _pick_cover(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar imagen de portada",
            "",
            "Imágenes (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if not file_path:
            return
        self._selected_image_path = file_path
        self._remove_cover = False
        self._set_preview_from_file(file_path)

    def _clear_cover(self) -> None:
        self._selected_image_path = None
        self._remove_cover = True
        self.lbl_preview.clear()
        self.lbl_preview.setText("Sin portada")

    def _set_preview_from_file(self, path: str) -> None:
        pix = QPixmap(path)
        if pix.isNull():
            return
        # Recorte cuadrado centrado para la vista previa
        side = min(pix.width(), pix.height())
        x = (pix.width() - side) // 2
        y = (pix.height() - side) // 2
        cropped = pix.copy(x, y, side, side).scaled(
            self.PREVIEW_SIZE,
            self.PREVIEW_SIZE,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        out = QPixmap(self.PREVIEW_SIZE, self.PREVIEW_SIZE)
        out.fill(Qt.GlobalColor.transparent)
        painter = QPainter(out)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(0, 0, self.PREVIEW_SIZE, self.PREVIEW_SIZE, 10, 10)
        painter.setClipPath(clip)
        painter.drawPixmap(0, 0, cropped)
        painter.end()
        self.lbl_preview.setPixmap(out)

    def _validate_and_accept(self) -> None:
        if self._playlist is None or not self._playlist.is_favorites:
            name = self.playlist_name
            if not name:
                QMessageBox.warning(
                    self,
                    "Nombre vacío",
                    "Escribe un nombre para la playlist.",
                )
                return
            if name.casefold() == FAVORITES_PLAYLIST_NAME.casefold():
                QMessageBox.warning(
                    self,
                    "Nombre reservado",
                    "El nombre 'Favoritos' está reservado para el sistema.",
                )
                return
        self.accept()