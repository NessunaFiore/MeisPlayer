"""Interruptor deslizable (on/off) estilizado con variables del tema activo."""

from typing import Optional

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QAbstractButton, QWidget

from meisplayer.ui.icons import theme_color


class ToggleSwitch(QAbstractButton):
    """Interruptor reutilizable para ajustes en Configuración."""

    def __init__(self, checked: bool = False, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(bool(checked))
        self.setFixedSize(44, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        on = self.isChecked()
        track_color = QColor(
            theme_color("accent", "#e879b9")
            if on
            else theme_color("outline", "#5a4b68")
        )
        if not self.isEnabled():
            track_color.setAlpha(110)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 12, 12)

        thumb_x = self.width() - 21 if on else 3
        thumb_color = QColor(
            theme_color("accent_foreground", "#ffffff")
            if on
            else theme_color("foreground", "#e6e6e6")
        )
        painter.setBrush(thumb_color)
        painter.drawEllipse(QRectF(thumb_x, 3, 18, 18))
        painter.end()