"""Motor de estilo Liquid Glass controlado por variables de tema e intensidad (0-100)."""

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import os
import sys
from typing import Dict, Optional

from PySide6.QtCore import QObject, QRectF, QSettings, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QWidget

from meisplayer.ui.theme.palette import is_light_color, live_theme_bus, mix_colors


class _ACCENT_POLICY(ctypes.Structure):
    _fields_ = [
        ("AccentState", ctypes.c_int),
        ("AccentFlags", ctypes.c_int),
        ("GradientColor", ctypes.c_uint32),
        ("AnimationId", ctypes.c_int),
    ]


class _WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
    _fields_ = [
        ("Attribute", ctypes.c_int),
        ("Data", ctypes.c_void_p),
        ("SizeOfData", ctypes.c_size_t),
    ]


class WindowsBackdropHelper:
    """Aplica efectos reales de Acrílico / Mica en Windows mediante ctypes (DWM / User32)."""

    DWMWA_SYSTEMBACKDROP_TYPE = 38
    DWMSBT_NONE = 1
    DWMSBT_MAINWINDOW = 2       # Mica
    DWMSBT_TRANSIENTWINDOW = 3  # Acrylic

    WCA_ACCENT_POLICY = 19
    ACCENT_DISABLED = 0
    ACCENT_ENABLE_BLURBEHIND = 3
    ACCENT_ENABLE_ACRYLICBLURBEHIND = 4

    @classmethod
    def windows_build(cls) -> int:
        if sys.platform != "win32":
            return 0
        try:
            return int(sys.getwindowsversion().build)
        except Exception:
            return 0

    @classmethod
    def backend_description(cls) -> str:
        build = cls.windows_build()
        if build >= 22621:
            return "Acrílico nativo de Windows 11 (DWM)"
        if build >= 17763:
            return "Acrílico nativo de Windows 10"
        return "Vidrio translúcido (modo de respaldo)"

    @classmethod
    def apply(
        cls,
        window: QWidget,
        enabled: bool,
        intensity: int,
        tint_hex: str,
    ) -> str:
        """Aplica o limpia el material nativo en una ventana visible sin lanzar errores."""
        if sys.platform != "win32" or window is None or not window.isWindow():
            return "fallback"
        if not window.isVisible():
            return "deferred"
        try:
            hwnd = int(window.winId())
        except Exception:
            return "fallback"

        build = cls.windows_build()
        active = bool(enabled and intensity > 0)

        # 1. Windows 11 22H2+ (DWMWA_SYSTEMBACKDROP_TYPE = 38)
        if build >= 22621:
            try:
                dwmapi = ctypes.WinDLL("dwmapi")
                backdrop = ctypes.c_int(
                    cls.DWMSBT_TRANSIENTWINDOW if active else cls.DWMSBT_NONE
                )
                hr = dwmapi.DwmSetWindowAttribute(
                    wintypes.HWND(hwnd),
                    ctypes.c_uint(cls.DWMWA_SYSTEMBACKDROP_TYPE),
                    ctypes.byref(backdrop),
                    ctypes.sizeof(backdrop),
                )
                if hr == 0:
                    return "acrylic_win11" if active else "none"
            except Exception:
                pass

        # 2. Windows 10/11 fallback: SetWindowCompositionAttribute
        if build >= 17763:
            try:
                user32 = ctypes.WinDLL("user32")
                set_wca = user32.SetWindowCompositionAttribute
                set_wca.argtypes = (
                    wintypes.HWND,
                    ctypes.POINTER(_WINDOWCOMPOSITIONATTRIBDATA),
                )
                set_wca.restype = ctypes.c_bool

                policy = _ACCENT_POLICY()
                if active:
                    c = QColor(tint_hex)
                    alpha = max(35, min(220, int(235 - (intensity / 100.0) * 145)))
                    abgr = (
                        (alpha << 24)
                        | (c.blue() << 16)
                        | (c.green() << 8)
                        | c.red()
                    )
                    policy.AccentState = cls.ACCENT_ENABLE_ACRYLICBLURBEHIND
                    policy.AccentFlags = 2
                    policy.GradientColor = abgr
                else:
                    policy.AccentState = cls.ACCENT_DISABLED
                    policy.AccentFlags = 0
                    policy.GradientColor = 0

                data = _WINDOWCOMPOSITIONATTRIBDATA()
                data.Attribute = cls.WCA_ACCENT_POLICY
                data.Data = ctypes.cast(ctypes.byref(policy), ctypes.c_void_p)
                data.SizeOfData = ctypes.sizeof(policy)
                if set_wca(wintypes.HWND(hwnd), ctypes.byref(data)):
                    return "acrylic_win10" if active else "none"
            except Exception:
                pass

        return "fallback"


@dataclass(frozen=True)
class GlassConfig:
    """Parámetros persistidos de Liquid Glass."""

    enabled: bool = True
    intensity: int = 60  # 0 (plano y limpio) a 100 (vidrio marcado)


@dataclass(frozen=True)
class GlassMetrics:
    """Variables derivadas de la intensidad (0..100) y de la paleta activa."""

    intensity: int
    factor: float  # 0.0 .. 1.0
    blur_radius_px: int
    saturation_pct: int
    panel_alpha: int
    subtle_panel_alpha: int
    border_alpha: int
    highlight_alpha: int
    shadow_alpha: int
    radius_px: int
    is_light_theme: bool
    panel_fill_css: str
    subtle_fill_css: str
    border_css: str
    highlight_css: str
    shadow_css: str


class LiquidGlassEngine(QObject):
    """
    Calcula, persiste y aplica las variables visuales de Liquid Glass en vivo
    sin animar desenfoques pesados de forma continua.
    """

    glass_changed = Signal(bool, int)  # (enabled, intensity)

    DEFAULT_ENABLED = True
    DEFAULT_INTENSITY = 60

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._enabled: bool = self.DEFAULT_ENABLED
        self._intensity: int = self.DEFAULT_INTENSITY
        self._load_settings()

    def _load_settings(self) -> None:
        settings = QSettings("MeiPlayer", "MeiPlayer")
        settings.sync()
        raw_enabled = settings.value("liquid_glass_enabled", self.DEFAULT_ENABLED)
        if isinstance(raw_enabled, str):
            self._enabled = raw_enabled.strip().lower() in ("1", "true", "yes", "on")
        else:
            self._enabled = bool(raw_enabled)

        raw_intensity = settings.value("liquid_glass_intensity", self.DEFAULT_INTENSITY)
        try:
            val = int(raw_intensity)
        except (TypeError, ValueError):
            val = self.DEFAULT_INTENSITY
        self._intensity = max(0, min(100, val))

    def _save_settings(self) -> None:
        settings = QSettings("MeiPlayer", "MeiPlayer")
        settings.setValue("liquid_glass_enabled", self._enabled)
        settings.setValue("liquid_glass_intensity", self._intensity)
        settings.sync()

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def intensity(self) -> int:
        return self._intensity

    def set_enabled(self, enabled: bool, save: bool = True) -> None:
        target = bool(enabled)
        if target == self._enabled:
            return
        self._enabled = target
        if save:
            self._save_settings()
        self.glass_changed.emit(self._enabled, self._intensity)
        self._reapply_app_stylesheet()

    def set_intensity(self, intensity: int, save: bool = True) -> None:
        clamped = max(0, min(100, int(intensity)))
        if clamped == self._intensity:
            return
        self._intensity = clamped
        if save:
            self._save_settings()
        self.glass_changed.emit(self._enabled, self._intensity)
        if self._enabled:
            self._reapply_app_stylesheet()

    @property
    def backend_label(self) -> str:
        return WindowsBackdropHelper.backend_description()

    def apply_to_window(self, window: QWidget, colors: Dict[str, str]) -> str:
        """Aplica transparencia real de ventana + material nativo (Acrílico/Mica)."""
        tint = colors.get("background", "#120913")
        if window is not None and window.isWindow():
            if self._enabled and self._intensity > 0:
                opacity = max(0.75, min(1.0, 1.0 - (self._intensity / 100.0) * 0.25))
            else:
                opacity = 1.0
            try:
                window.setWindowOpacity(opacity)
            except Exception:
                pass
        return WindowsBackdropHelper.apply(
            window=window,
            enabled=self._enabled,
            intensity=self._intensity,
            tint_hex=tint,
        )

    def _reapply_app_stylesheet(self) -> None:
        app = QApplication.instance()
        if app is None:
            return
        from ui.styles import apply_dark_theme
        from ui.theme_manager import theme_manager

        apply_dark_theme(app, theme_manager.current_theme_id)

    def compute_metrics(self, colors: Dict[str, str]) -> GlassMetrics:
        """
        Deriva todas las variables de vidrio a partir de la intensidad activa.
        A intensidad 0 -> plano, limpio y de máximo contraste.
        A intensidad 100 -> vidrio translúcido marcado con borde luminoso y sombra suave.
        """
        bg_hex = colors.get("background", "#120913")
        surface_hex = colors.get("surface", colors.get("field", bg_hex))
        accent_hex = colors.get("accent", "#F044A8")
        fg_hex = colors.get("foreground", "#FFFFFF")
        outline_hex = colors.get("outline", "#666666")
        light = is_light_color(bg_hex)

        if not self._enabled or self._intensity <= 0:
            eff_intensity = 0 if not self._enabled else 0
            f = 0.0
            blur_px = 0
            sat_pct = 100
            panel_alpha = 255
            subtle_alpha = 245 if not light else 250
            border_alpha = 220 if not light else 190
            highlight_alpha = 0
            shadow_alpha = 0
            radius_px = 10
        else:
            eff_intensity = self._intensity
            f = eff_intensity / 100.0
            blur_px = int(round(4 + f * 24))
            sat_pct = int(round(100 + f * 65))
            max_translucency = 0.42 if not light else 0.34
            panel_alpha = int(round(255 * (1.0 - f * max_translucency)))
            subtle_alpha = int(round(panel_alpha * 0.78))
            border_alpha = int(round(90 + f * 145))
            highlight_alpha = int(round(24 + f * 115))
            shadow_alpha = int(round(25 + f * 125))
            radius_px = int(round(10 + f * 6))

        base_glass_hex = mix_colors(surface_hex, accent_hex, 0.08 * f) if f > 0 else surface_hex
        subtle_glass_hex = (
            mix_colors(bg_hex, accent_hex, 0.05 * f) if f > 0 else colors.get("field", bg_hex)
        )
        border_tint_hex = (
            mix_colors(outline_hex, "#FFFFFF" if not light else accent_hex, 0.35 * f)
            if f > 0
            else outline_hex
        )
        highlight_tint_hex = "#FFFFFF" if not light else "#FFFFFF"
        shadow_tint_hex = "#000000" if not light else mix_colors(bg_hex, "#000000", 0.45)

        def _rgba(hex_c: str, alpha: int) -> str:
            c = QColor(hex_c)
            a = max(0, min(255, int(alpha)))
            return f"rgba({c.red()}, {c.green()}, {c.blue()}, {a})"

        return GlassMetrics(
            intensity=eff_intensity,
            factor=f,
            blur_radius_px=blur_px,
            saturation_pct=sat_pct,
            panel_alpha=panel_alpha,
            subtle_panel_alpha=subtle_alpha,
            border_alpha=border_alpha,
            highlight_alpha=highlight_alpha,
            shadow_alpha=shadow_alpha,
            radius_px=radius_px,
            is_light_theme=light,
            panel_fill_css=_rgba(base_glass_hex, panel_alpha),
            subtle_fill_css=_rgba(subtle_glass_hex, subtle_alpha),
            border_css=_rgba(border_tint_hex, border_alpha),
            highlight_css=_rgba(highlight_tint_hex, highlight_alpha),
            shadow_css=_rgba(shadow_tint_hex, shadow_alpha),
        )

    def build_qss_overlay(self, colors: Dict[str, str], font_family: str) -> str:
        """
        Genera reglas QSS de Liquid Glass aplicables sobre las paletas existentes
        y el tema Vinil sin romper el contraste.
        """
        m = self.compute_metrics(colors)
        fg = colors.get("foreground", "#FFFFFF")
        accent = colors.get("accent", "#E879B9")
        accent_fg = colors.get("accent_foreground", "#141414")
        secondary = colors.get("secondary", "#B0A4BD")
        hover_col = colors.get("hover", "#2D2238")

        if not self._enabled or m.factor <= 0.0:
            return f"""
                QFrame#sidebar {{
                    background-color: {colors["sidebar"]};
                    border-right: 1px solid {colors["outline"]};
                }}
                QFrame#songPanel, QFrame#webResultRow, QFrame#historyEntryCard, QFrame#historialCard {{
                    background-color: {colors["song_panel"]};
                    border: 1px solid {colors["outline"]};
                    border-radius: 12px;
                }}
                QFrame#actionBar {{
                    background-color: {colors["action_bar"]};
                    border: 1px solid {accent};
                    border-radius: 10px;
                }}
                QFrame#persistentMiniPlayer {{
                    background-color: {colors.get("surface", colors["field"])};
                    border-top: 1px solid {colors["outline"]};
                }}
                QFrame#floatingContextMenu {{
                    background-color: {colors.get("surface", colors["field"])};
                    border: 1px solid {colors["outline"]};
                    border-radius: 10px;
                }}
                QFrame#toastWidget {{
                    background-color: {colors.get("surface", colors["field"])};
                    border: 1px solid {accent};
                    border-radius: 10px;
                }}
            """

        top_ref_1 = m.highlight_css
        top_ref_2 = "rgba(255, 255, 255, 0)"
        glass_grad = (
            f"qlineargradient(x1:0, y1:0, x2:0, y2:1, "
            f"stop:0 {top_ref_1}, stop:0.12 {top_ref_2}, stop:1 {m.panel_fill_css})"
        )
        subtle_grad = (
            f"qlineargradient(x1:0, y1:0, x2:0, y2:1, "
            f"stop:0 {m.highlight_css}, stop:0.18 {m.subtle_fill_css}, stop:1 {m.subtle_fill_css})"
        )

        return f"""
            QFrame#sidebar {{
                background: {glass_grad};
                border-right: 1px solid {m.border_css};
            }}
            QFrame#rightSideDrawer {{
                background: {glass_grad};
                border-left: 1px solid {m.border_css};
            }}
            QFrame#songPanel {{
                background: {glass_grad};
                border: 1px solid {m.border_css};
                border-radius: {m.radius_px}px;
            }}
            QFrame#actionBar {{
                background: {subtle_grad};
                border: 1px solid {m.border_css};
                border-radius: {max(8, m.radius_px - 2)}px;
            }}
            QFrame#webResultRow, QFrame#historyEntryCard, QFrame#historialCard {{
                background: {subtle_grad};
                border: 1px solid {m.border_css};
                border-radius: {max(8, m.radius_px - 4)}px;
            }}
            QFrame#webResultRow:hover, QFrame#historyEntryCard:hover, QFrame#historialCard:hover {{
                background-color: {hover_col};
                border-color: {accent};
            }}
            QFrame#persistentMiniPlayer {{
                background: {glass_grad};
                border-top: 1px solid {m.border_css};
            }}
            QFrame#floatingContextMenu {{
                background: {glass_grad};
                border: 1px solid {m.border_css};
                border-radius: {max(8, m.radius_px - 2)}px;
            }}
            QFrame#toastWidget {{
                background: {glass_grad};
                border: 1px solid {accent};
                border-radius: {max(8, m.radius_px - 2)}px;
            }}
            QLineEdit, QComboBox {{
                background-color: {m.subtle_fill_css};
                color: {fg};
                border: 1px solid {m.border_css};
                border-radius: {max(7, m.radius_px - 4)}px;
                font-family: "{font_family}";
            }}
            QPushButton {{
                background-color: {m.subtle_fill_css};
                color: {fg};
                border: 1px solid {m.border_css};
                border-radius: {max(7, m.radius_px - 4)}px;
                font-family: "{font_family}";
            }}
            QPushButton:hover {{
                background-color: {hover_col};
                border-color: {accent};
            }}
            QPushButton:disabled {{
                color: {secondary};
            }}
            QPushButton#primaryButton {{
                background-color: {accent};
                color: {accent_fg};
                border: 1px solid {accent};
                font-weight: 700;
            }}
            QPushButton#primaryButton:hover {{
                background-color: {colors.get("accent_hover", accent)};
            }}
        """

    @staticmethod
    def paint_glass_panel(
        painter: QPainter,
        rect: QRectF,
        colors: Dict[str, str],
        metrics: Optional[GlassMetrics] = None,
        radius: float = 12.0,
    ) -> None:
        """Dibuja un panel con borde fino luminoso y reflejo superior sutil."""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        m = metrics
        if m is None:
            m = liquid_glass_engine.compute_metrics(colors)

        path = QPainterPath()
        path.addRoundedRect(rect, radius, radius)

        if m.factor > 0.0:
            grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            top_c = QColor(m.highlight_css) if m.highlight_alpha > 0 else QColor(colors.get("surface", "#22182A"))
            top_c.setAlpha(min(255, int(65 * m.factor + 25)))
            bot_c = QColor(colors.get("surface", colors.get("background", "#181020")))
            bot_c.setAlpha(m.panel_alpha)
            grad.setColorAt(0.0, top_c)
            grad.setColorAt(0.35, QColor(bot_c.red(), bot_c.green(), bot_c.blue(), m.panel_alpha))
            grad.setColorAt(1.0, QColor(bot_c.red(), bot_c.green(), bot_c.blue(), min(255, m.panel_alpha + 15)))
            painter.fillPath(path, grad)
        else:
            painter.fillPath(path, QColor(colors.get("surface", colors.get("background", "#181020"))))

        pen_color = QColor(colors.get("outline", "#444444"))
        if m.factor > 0.0:
            pen_color.setAlpha(m.border_alpha)
        painter.setPen(QPen(pen_color, 1.0))
        painter.drawPath(path)
        painter.restore()


def supports_native_acrylic() -> bool:
    """Indica si el sistema Windows soporta atributos de composición moderna."""
    if sys.platform != "win32":
        return False
    try:
        ver = sys.getwindowsversion()
        return ver.major >= 10 and ver.build >= 22000
    except Exception:
        return False


liquid_glass_engine = LiquidGlassEngine()
live_theme_bus.theme_changed.connect(
    lambda _tid: liquid_glass_engine.glass_changed.emit(
        liquid_glass_engine.enabled,
        liquid_glass_engine.intensity,
    )
)