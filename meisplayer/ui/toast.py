"""Avisos breves tipo toast no bloqueantes estilizados con variables del tema."""

from typing import Optional

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QWidget

from meisplayer.ui.icons import theme_color


class ToastWidget(QFrame):
    """Pequeña notificación flotante centrada en la parte inferior de la ventana."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("toastWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setWindowFlags(Qt.WindowType.SubWindow)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 9, 16, 9)
        layout.setSpacing(8)

        self._label = QLabel("", self)
        self._label.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._label)

        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity)

        self._anim = QPropertyAnimation(self._opacity, b"opacity", self)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._fade_out)

        self.apply_theme()
        self.hide()

    def apply_theme(self) -> None:
        surface = theme_color("surface", theme_color("field", "#251c2e"))
        border = theme_color("accent", "#e879b9")
        fg = theme_color("foreground", "#ffffff")
        self.setStyleSheet(
            f"QFrame#toastWidget {{"
            f"  background-color: {surface};"
            f"  border: 1px solid {border};"
            f"  border-radius: 10px;"
            f"}}"
        )
        self._label.setStyleSheet(f"color: {fg}; background: transparent; border: none;")

    def show_message(self, message: str, duration_ms: int = 2200) -> None:
        if not message:
            return
        self.apply_theme()
        self._label.setText(message)
        self.adjustSize()
        self._reposition()

        self._hide_timer.stop()
        self._anim.stop()
        self.show()
        self.raise_()

        self._anim.setDuration(140)
        self._anim.setStartValue(self._opacity.opacity())
        self._anim.setEndValue(1.0)
        self._anim.start()

        self._hide_timer.start(max(900, int(duration_ms)))

    def _fade_out(self) -> None:
        self._anim.stop()
        self._anim.setDuration(180)
        self._anim.setStartValue(self._opacity.opacity())
        self._anim.setEndValue(0.0)

        def _on_done():
            if self._opacity.opacity() <= 0.01:
                self.hide()

        try:
            self._anim.finished.disconnect()
        except Exception:
            pass
        self._anim.finished.connect(_on_done)
        self._anim.start()

    def _reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        pw = parent.width()
        ph = parent.height()
        w = min(max(self.width(), 160), max(160, pw - 40))
        self.setFixedWidth(w)
        h = self.sizeHint().height()
        self.resize(w, h)
        x = (pw - w) // 2
        y = max(16, ph - h - 84)
        self.move(x, y)


class ToastManager:
    """Administra una instancia reutilizable de ToastWidget por ventana."""

    def __init__(self, parent_window: QWidget) -> None:
        self._window = parent_window
        self._toast: Optional[ToastWidget] = None

    def show(self, message: str, duration_ms: int = 2200) -> None:
        if self._window is None:
            return
        if self._toast is None:
            self._toast = ToastWidget(self._window)
        self._toast.show_message(message, duration_ms=duration_ms)