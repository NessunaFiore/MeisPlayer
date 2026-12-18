"""Constantes de tamaño de ventana, centrado sin parpadeos y enfoque nativo (Hito 1)."""

import ctypes
import sys
from dataclasses import dataclass
from typing import Callable, Optional

from PySide6.QtCore import QSize, QTimer, Qt
from PySide6.QtWidgets import QApplication, QWidget

# ============================================================================
# Constantes de tamaño de ventana (fáciles de ajustar)
# ============================================================================
WINDOW_MIN_WIDTH = 900
WINDOW_MIN_HEIGHT = 640
WINDOW_DEFAULT_WIDTH = 1080
WINDOW_DEFAULT_HEIGHT = 740
WINDOW_MAX_WIDTH = 1600
WINDOW_MAX_HEIGHT = 1000

# Constantes para el tema especial "Vinil"
VINYL_MIN_WIDTH = 900
VINYL_MIN_HEIGHT = 560
VINYL_DEFAULT_WIDTH = 1054
VINYL_DEFAULT_HEIGHT = 658
VINYL_MAX_WIDTH = 1440
VINYL_MAX_HEIGHT = 900


@dataclass(frozen=True)
class WindowBounds:
    """Define y aplica límites mínimo, predeterminado y máximo a una ventana."""

    min_width: int
    min_height: int
    default_width: int
    default_height: int
    max_width: int
    max_height: int

    @classmethod
    def for_layout(cls, layout: str) -> "WindowBounds":
        if layout == "vinyl":
            return cls(
                min_width=VINYL_MIN_WIDTH,
                min_height=VINYL_MIN_HEIGHT,
                default_width=VINYL_DEFAULT_WIDTH,
                default_height=VINYL_DEFAULT_HEIGHT,
                max_width=VINYL_MAX_WIDTH,
                max_height=VINYL_MAX_HEIGHT,
            )
        return cls(
            min_width=WINDOW_MIN_WIDTH,
            min_height=WINDOW_MIN_HEIGHT,
            default_width=WINDOW_DEFAULT_WIDTH,
            default_height=WINDOW_DEFAULT_HEIGHT,
            max_width=WINDOW_MAX_WIDTH,
            max_height=WINDOW_MAX_HEIGHT,
        )

    def apply_to(self, window: QWidget) -> None:
        """Aplica mínimo, máximo y tamaño inicial respetando la pantalla activa."""
        screen = window.screen() or QApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            effective_max_w = max(self.min_width, min(self.max_width, available.width()))
            effective_max_h = max(self.min_height, min(self.max_height, available.height()))
        else:
            effective_max_w = self.max_width
            effective_max_h = self.max_height

        initial_w = max(self.min_width, min(self.default_width, effective_max_w))
        initial_h = max(self.min_height, min(self.default_height, effective_max_h))

        window.setMinimumSize(QSize(self.min_width, self.min_height))
        # No limitar maximumSize por debajo de la pantalla para que el botón Maximizar funcione siempre
        window.setMaximumSize(QSize(16777215, 16777215))
        window.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        window.resize(initial_w, initial_h)


class WindowPositioner:
    """Centra, revela sin parpadeo y trae al frente una ventana en Windows."""

    REVEAL_DELAY_MS = 25

    @staticmethod
    def center_on_screen(window: QWidget) -> None:
        screen = window.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        frame = window.frameGeometry()
        frame.moveCenter(available.center())
        x = max(available.left(), min(frame.left(), available.right() - frame.width()))
        y = max(available.top(), min(frame.top(), available.bottom() - frame.height()))
        window.move(x, y)

    @classmethod
    def show_centered_without_flicker(
        cls,
        window: QWidget,
        on_before_reveal: Optional[Callable[[], None]] = None,
        on_visible: Optional[Callable[[], None]] = None,
    ) -> None:
        """
        Prepara la ventana oculta, calcula su layout, la centra en pantalla y
        solo la revela cuando ya está completamente dibujada y posicionada.
        """
        window.ensurePolished()
        if window.layout() is not None:
            window.layout().activate()
        cls.center_on_screen(window)

        window.setWindowOpacity(0.0)
        window.show()

        def _reveal() -> None:
            cls.center_on_screen(window)
            if callable(on_before_reveal):
                on_before_reveal()
            window.repaint()
            app = QApplication.instance()
            if app is not None:
                app.processEvents()
            window.setWindowOpacity(1.0)
            window.raise_()
            window.activateWindow()
            if callable(on_visible):
                on_visible()

        QTimer.singleShot(cls.REVEAL_DELAY_MS, _reveal)

    @staticmethod
    def focus_existing_window(window: QWidget) -> None:
        """Restaura si está minimizada o en bandeja y la trae al frente."""
        if not window.isVisible():
            window.show()
        if window.windowState() & Qt.WindowState.WindowMinimized:
            window.setWindowState(
                (window.windowState() & ~Qt.WindowState.WindowMinimized)
                | Qt.WindowState.WindowActive
            )
        else:
            window.showNormal()

        window.setWindowOpacity(1.0)
        window.raise_()
        window.activateWindow()
        WindowPositioner._bring_to_front_win32(window)

    @staticmethod
    def _bring_to_front_win32(window: QWidget) -> None:
        if sys.platform != "win32":
            return
        try:
            hwnd = int(window.winId())
            user32 = ctypes.windll.user32
            SW_RESTORE = 9
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, SW_RESTORE)
            user32.SetForegroundWindow(hwnd)
        except Exception:
            pass
