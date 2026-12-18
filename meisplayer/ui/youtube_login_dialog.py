"""Diálogo oficial de inicio de sesión con Google (OAuth 2.0 Loopback + PKCE).

Abre la pantalla oficial de permisos de Google en el navegador predeterminado
del sistema y recibe la autorización automáticamente en segundo plano sin
navegador embebido ni lectura de cookies de Chrome.
"""

import os
import threading
from typing import Optional

from PySide6.QtCore import QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFont, QIcon
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from meisplayer.integrations.youtube_auth import YouTubeAuthService
from meisplayer.ui.icons import load_resource_pixmap, theme_color


class YouTubeLoginDialog(QDialog):
    """Conecta la cuenta de YouTube mediante Google OAuth 2.0 en el navegador predeterminado."""

    _open_url_requested = Signal(str)
    _auth_finished = Signal(bool, str)

    def __init__(
        self,
        auth_service: YouTubeAuthService,
        parent: Optional[QWidget] = None,
        auto_open_browser: bool = True,
    ) -> None:
        super().__init__(parent)
        self._auth_service = auth_service
        self._cancel_event = threading.Event()
        self._busy = False
        self._last_auth_url = ""

        self.setWindowTitle("Iniciar sesión en YouTube")
        self.setMinimumSize(490, 300)
        self.setMaximumWidth(560)

        self._open_url_requested.connect(self._open_in_browser)
        self._auth_finished.connect(self._on_auth_finished)

        self._build_ui()
        self.adjustSize()

        if auto_open_browser and self._auth_service.oauth_client.is_configured():
            self._start_oauth()

    def _build_ui(self) -> None:
        bg = theme_color("background", "#1b0b1c")
        panel = theme_color("field", "#281f33")
        fg = theme_color("foreground", "#ffffff")
        secondary = theme_color("secondary", "#b0a4bd")
        accent = theme_color("accent", "#e879b9")
        accent_fg = theme_color("accent_foreground", "#141414")
        outline = theme_color("outline", "#3a2d47")
        hover = theme_color("hover", "#35172f")

        self.setStyleSheet(f"QDialog {{ background-color: {bg}; color: {fg}; }}")

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(10)
        yt_pm = load_resource_pixmap(
            os.path.join("recursos", "YouTube_Icon", "Digital", "01 Red", "yt_icon_red_digital.png"),
            size=24,
        )
        if not yt_pm.isNull():
            lbl_icon = QLabel(self)
            lbl_icon.setPixmap(yt_pm)
            lbl_icon.setStyleSheet("background: transparent;")
            header.addWidget(lbl_icon)

        lbl_title = QLabel("Conectar cuenta de YouTube", self)
        lbl_title.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        lbl_title.setStyleSheet(f"color: {fg}; background: transparent;")
        header.addWidget(lbl_title, 1)
        root.addLayout(header)

        card = QFrame(self)
        card.setStyleSheet(
            f"QFrame {{ background: {panel}; border: 1px solid {outline}; border-radius: 10px; }}"
        )
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(8)

        steps = QLabel(
            "1. Se abrirá la pantalla oficial de permisos de Google en tu navegador predeterminado.\n"
            "2. Elige tu cuenta y acepta el permiso de solo lectura de tus playlists de YouTube.\n"
            "3. Esta ventana se conectará automáticamente al terminar.",
            card,
        )
        steps.setWordWrap(True)
        steps.setStyleSheet(f"color: {fg}; font-size: 9.5pt; border: none; background: transparent;")
        cl.addWidget(steps)

        privacy = QLabel(
            "Privacidad: los tokens se guardan cifrados con Windows DPAPI únicamente en este equipo.",
            card,
        )
        privacy.setWordWrap(True)
        privacy.setStyleSheet(
            f"color: {secondary}; font-size: 8.5pt; border: none; background: transparent;"
        )
        cl.addWidget(privacy)
        root.addWidget(card)

        self.lbl_status = QLabel("", self)
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setStyleSheet(
            f"color: {secondary}; font-size: 9pt; background: transparent;"
        )
        root.addWidget(self.lbl_status)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        secondary_css = (
            f"QPushButton {{ background: {panel}; color: {fg}; border: 1px solid {outline}; "
            "border-radius: 7px; padding: 7px 12px; font-weight: 600; }}"
            f"QPushButton:hover {{ background: {hover}; }}"
            "QPushButton:disabled { opacity: 0.45; }"
        )

        self.btn_reopen = QPushButton("Abrir navegador de nuevo", self)
        if not yt_pm.isNull():
            self.btn_reopen.setIcon(QIcon(yt_pm))
            self.btn_reopen.setIconSize(QSize(16, 16))
        self.btn_reopen.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reopen.setStyleSheet(secondary_css)
        self.btn_reopen.setEnabled(False)
        self.btn_reopen.clicked.connect(
            lambda: self._open_in_browser(self._last_auth_url) if self._last_auth_url else None
        )
        btn_row.addWidget(self.btn_reopen)

        btn_row.addStretch(1)

        self.btn_cancel = QPushButton("Cancelar", self)
        self.btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancel.setStyleSheet(secondary_css)
        self.btn_cancel.clicked.connect(self._cancel_and_close)
        btn_row.addWidget(self.btn_cancel)

        self.btn_connect = QPushButton("Iniciar sesión con Google", self)
        self.btn_connect.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_connect.setStyleSheet(
            f"QPushButton {{ background: {accent}; color: {accent_fg}; "
            "border: none; border-radius: 7px; padding: 7px 16px; font-weight: 700; }}"
            "QPushButton:disabled { opacity: 0.45; }"
        )
        self.btn_connect.clicked.connect(self._start_oauth)
        btn_row.addWidget(self.btn_connect)
        root.addLayout(btn_row)

    def _open_in_browser(self, url: str) -> None:
        self._last_auth_url = url
        self.btn_reopen.setEnabled(bool(url))
        if url:
            QDesktopServices.openUrl(QUrl(url))

    def _start_oauth(self) -> None:
        if self._busy:
            return
        self._busy = True
        self._cancel_event.clear()
        self.btn_connect.setEnabled(False)
        self.lbl_status.setStyleSheet(
            f"color: {theme_color('foreground', '#ffffff')}; font-size: 9pt; background: transparent;"
        )
        self.lbl_status.setText(
            "Esperando autorización en tu navegador predeterminado..."
        )

        threading.Thread(
            target=self._oauth_worker,
            name="google-oauth-loopback",
            daemon=True,
        ).start()

    def _oauth_worker(self) -> None:
        ok, message = self._auth_service.login_with_google_oauth(
            on_url_ready=lambda url: self._open_url_requested.emit(url),
            cancel_event=self._cancel_event,
        )
        self._auth_finished.emit(ok, message)

    def _on_auth_finished(self, ok: bool, message: str) -> None:
        self._busy = False
        self.btn_connect.setEnabled(True)
        if ok:
            self.lbl_status.setStyleSheet(
                f"color: {theme_color('success', '#4caf50')}; font-weight: 600; background: transparent;"
            )
            self.lbl_status.setText(message)
            self.accept()
        else:
            if not self._cancel_event.is_set():
                self.lbl_status.setStyleSheet(
                    f"color: {theme_color('error', '#e55353')}; font-size: 9pt; background: transparent;"
                )
                self.lbl_status.setText(message)

    def _cancel_and_close(self) -> None:
        self._cancel_event.set()
        self.reject()

    def closeEvent(self, event) -> None:
        self._cancel_event.set()
        super().closeEvent(event)
