"""Sección independiente 'Apoyar' en la barra lateral izquierda."""

import os

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from Conf_idioma.idioma_manager import tr
from meisplayer.ui.theme.palette import live_theme_bus
from ui.styles import THEME_DARK, resource_path


class ApoyarPage(QWidget):
    """Página dedicada para apoyar el proyecto (Ko-fi y contacto)."""

    KOFI_URL = "https://ko-fi.com/xannystar"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self._refresh_theme_styles()
        live_theme_bus.theme_changed.connect(self._refresh_theme_styles)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 30, 32, 30)
        layout.setSpacing(14)

        self._lbl_title = QLabel(tr("apoyar_titulo"), self)
        layout.addWidget(self._lbl_title)

        self._lbl_msg = QLabel(tr("apoyar_mensaje"), self)
        self._lbl_msg.setWordWrap(True)
        layout.addWidget(self._lbl_msg)

        logo_path = resource_path(os.path.join("recursos", "kofi", "kofi_logo.png"))
        self._kofi_btn = None
        if os.path.isfile(logo_path):
            logo = QPixmap(logo_path)
            if not logo.isNull():
                btn = QPushButton(self)
                btn.setIcon(QIcon(logo))
                btn.setIconSize(QSize(195, 54))
                btn.setFixedSize(210, 64)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setToolTip(tr("apoyar_kofi_tooltip"))
                btn.setStyleSheet(
                    "QPushButton{background:transparent;border:none;padding:0;border-radius:8px;}"
                    "QPushButton:hover{background:rgba(255,255,255,0.08);}"
                )
                btn.clicked.connect(
                    lambda: QDesktopServices.openUrl(QUrl(self.KOFI_URL))
                )
                self._kofi_btn = btn
                layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignLeft)

        self._lbl_contact = QLabel("", self)
        self._lbl_contact.setWordWrap(True)
        layout.addWidget(self._lbl_contact)

        layout.addStretch(1)

    def _refresh_theme_styles(self, _theme_id: str = "") -> None:
        accent = THEME_DARK.get("accent", "#E879B9")
        fg = THEME_DARK.get("foreground", "#FFFFFF")
        self._lbl_title.setStyleSheet(
            f"font-size: 20pt; font-weight: 700; color: {accent}; background: transparent;"
        )
        self._lbl_msg.setStyleSheet(
            f"font-size: 10.5pt; color: {fg}; background: transparent;"
        )
        self._lbl_contact.setText(tr("apoyar_contacto", color=accent))
        self._lbl_contact.setStyleSheet(
            f"font-size: 10pt; color: {fg}; background: transparent;"
        )
