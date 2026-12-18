# styles.py
import ctypes
import hashlib
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QSettings, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QFont, QFontDatabase, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from meisplayer.ui.theme.glass_engine import liquid_glass_engine
from meisplayer.ui.theme.palette import is_light_color, live_theme_bus
from ui.theme_manager import theme_manager

THEME_DARK = dict(theme_manager.current_theme.colors)

_cover_download_executor = ThreadPoolExecutor(
    max_workers=4,
    thread_name_prefix="cover-download",
)
FUENTE_WINDOWS = "windows"
FUENTE_MINECRAFT = "minecraft"
_fuente_minecraft_cargada = None
_fuente_interfaz_actual = "Segoe UI"


def resource_path(relative_path):
    source_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    base_path = getattr(sys, "_MEIPASS", source_path)
    return os.path.join(base_path, relative_path)


def cargar_fuente_minecraft():
    global _fuente_minecraft_cargada
    if _fuente_minecraft_cargada is not None:
        return _fuente_minecraft_cargada

    ruta_fuente = resource_path(
        os.path.join("recursos", "fuentes", "Minecraft.ttf")
    )
    if not os.path.isfile(ruta_fuente):
        print(f"No se encontró la fuente Minecraft: {ruta_fuente}")
        _fuente_minecraft_cargada = "Segoe UI"
        return _fuente_minecraft_cargada

    font_id = QFontDatabase.addApplicationFont(ruta_fuente)
    familias = (
        QFontDatabase.applicationFontFamilies(font_id)
        if font_id >= 0
        else []
    )
    if not familias:
        print(f"No se pudo cargar la fuente Minecraft: {ruta_fuente}")
        _fuente_minecraft_cargada = "Segoe UI"
        return _fuente_minecraft_cargada
    _fuente_minecraft_cargada = familias[0]
    return _fuente_minecraft_cargada


def obtener_fuente_seleccionada():
    settings = QSettings("MeiPlayer", "MeiPlayer")
    settings.sync()
    if settings.status() != QSettings.Status.NoError:
        raise OSError("No se pudo leer la preferencia de fuente.")

    fuente = settings.value("font_family", FUENTE_WINDOWS)
    if fuente not in (FUENTE_WINDOWS, FUENTE_MINECRAFT):
        return FUENTE_WINDOWS
    return fuente


def guardar_fuente_seleccionada(fuente):
    if fuente not in (FUENTE_WINDOWS, FUENTE_MINECRAFT):
        raise ValueError("La fuente seleccionada no es válida.")

    settings = QSettings("MeiPlayer", "MeiPlayer")
    settings.setValue("font_family", fuente)
    settings.sync()
    if settings.status() != QSettings.Status.NoError:
        raise OSError("No se pudo guardar la preferencia de fuente.")


def obtener_familia_fuente_actual():
    return _fuente_interfaz_actual


def _color_to_colorref(color):
    rgb = color.lstrip("#")
    return int(rgb[4:6] + rgb[2:4] + rgb[0:2], 16)


def build_app_stylesheet(colors: dict, font_family: str) -> str:
    base_qss = f"""
        QWidget {{
            background-color: {colors["background"]};
            color: {colors["foreground"]};
            font-family: "{font_family}";
            font-size: 9.5pt;
        }}
        QFrame#sidebar {{
            background-color: {colors["sidebar"]};
            border-right: 1px solid {colors["outline"]};
        }}
        QFrame#songPanel {{
            background-color: {colors["song_panel"]};
            border: 1px solid {colors["outline"]};
            border-radius: 14px;
        }}
        QFrame#actionBar {{
            background-color: {colors["action_bar"]};
            border: 1px solid {colors["outline"]};
            border-radius: 12px;
        }}
        QLineEdit, QComboBox {{
            background-color: {colors["field"]};
            color: {colors["foreground"]};
            border: 1px solid {colors["input_border"]};
            border-radius: 10px;
            padding: 8px 14px;
            selection-background-color: {colors["accent"]};
            selection-color: {colors["accent_foreground"]};
        }}
        QLineEdit:focus, QComboBox:focus {{
            border-color: {colors["accent"]};
        }}
        QComboBox::drop-down {{ border: 0; padding-right: 8px; }}
        QComboBox QAbstractItemView {{
            background-color: {colors["field"]};
            color: {colors["foreground"]};
            selection-background-color: {colors["hover"]};
            border: 1px solid {colors["outline"]};
            border-radius: 8px;
            padding: 4px;
        }}
        QPushButton {{
            background-color: {colors["button"]};
            color: {colors["foreground"]};
            border: 1px solid {colors["button_border"]};
            border-radius: 10px;
            padding: 8px 15px;
            font-weight: 600;
        }}
        QPushButton:hover {{
            background-color: {colors["hover"]};
            border-color: {colors["outline"]};
        }}
        QPushButton:disabled {{ color: {colors["secondary"]}; }}
        QPushButton#primaryButton {{
            background-color: {colors["accent"]};
            color: {colors["accent_foreground"]};
            border: 1px solid {colors["accent"]};
            border-radius: 10px;
            font-weight: 700;
        }}
        QPushButton#primaryButton:hover {{
            background-color: {colors["accent_hover"]};
        }}
        QToolButton#navButton {{
            background-color: transparent;
            color: {colors["secondary"]};
            border: none;
            border-radius: 10px;
            padding: 8px 12px;
            font-size: 9.5pt;
            font-weight: 600;
            text-align: left;
        }}
        QToolButton#navButton:hover {{
            background-color: {colors["hover"]};
            color: {colors["foreground"]};
        }}
        QToolButton#navButton:checked {{
            background-color: {colors["nav_selected"]};
            color: {colors["nav_selected_foreground"]};
            font-weight: 700;
        }}
        QListView {{
            font-family: "{font_family}";
            background-color: transparent;
            border: none;
            outline: 0;
            padding: 2px 6px;
        }}
        QTableWidget {{
            background-color: {colors["table_background"]};
            alternate-background-color: {colors["table_alternate"]};
            border: 1px solid {colors["outline"]};
            border-radius: 12px;
            gridline-color: {colors["table_grid"]};
            selection-background-color: {colors["table_selection"]};
        }}
        QHeaderView::section {{
            background-color: {colors["table_header"]};
            color: {colors["secondary"]};
            border: none;
            border-bottom: 1px solid {colors["outline"]};
            padding: 8px 10px;
            font-size: 8.5pt;
            font-weight: 700;
        }}
        QScrollBar:vertical {{
            background: transparent;
            width: 5px;
            margin: 2px 0;
        }}
        QScrollBar::handle:vertical {{
            background: rgba(255, 255, 255, 0.16);
            min-height: 28px;
            border-radius: 2px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: rgba(255, 255, 255, 0.30);
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
            height: 0;
            background: transparent;
        }}
        QScrollBar:horizontal {{
            background: transparent;
            height: 5px;
            margin: 0 2px;
        }}
        QScrollBar::handle:horizontal {{
            background: rgba(255, 255, 255, 0.16);
            min-width: 28px;
            border-radius: 2px;
        }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
        QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
            width: 0;
            background: transparent;
        }}
        QToolTip {{
            background-color: {colors["field"]};
            color: {colors["foreground"]};
            border: 1px solid {colors["outline"]};
            border-radius: 8px;
            padding: 6px 10px;
        }}
    """
    glass_qss = liquid_glass_engine.build_qss_overlay(colors, font_family)
    return base_qss + "\n" + glass_qss


def apply_dark_theme(app, theme_id=None):
    """Aplica el tema, paleta y estilo Liquid Glass al instante."""
    global _fuente_interfaz_actual
    target_id = theme_id or theme_manager.current_theme_id
    theme = theme_manager.activate_theme(target_id)
    THEME_DARK.clear()
    THEME_DARK.update(theme.colors)

    if theme.layout != "vinyl":
        font_family = (
            cargar_fuente_minecraft()
            if obtener_fuente_seleccionada() == FUENTE_MINECRAFT
            else "Segoe UI"
        )
    else:
        font_family = "Segoe UI"
    _fuente_interfaz_actual = font_family

    app.setStyle("Fusion")
    app.setStyleSheet(build_app_stylesheet(THEME_DARK, font_family))

    for top_win in app.topLevelWidgets():
        if top_win.isWindow() and top_win.isVisible():
            aplicar_barra_titulo_oscura(top_win)
            liquid_glass_engine.apply_to_window(top_win, THEME_DARK)

    live_theme_bus.theme_changed.emit(theme.theme_id)


class _ThemeCrossfadeOverlay(QWidget):
    """Superposición ligera de 1 fotograma para transicionar colores sin congelar Qt."""

    def __init__(self, parent: QWidget, snapshot: QPixmap, duration_ms: int = 210) -> None:
        super().__init__(parent)
        self._snapshot = snapshot
        self._opacity = 1.0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(parent.rect())
        self.show()
        self.raise_()

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(max(80, int(duration_ms)))
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_step)
        self._anim.finished.connect(self.deleteLater)
        self._anim.start()

    def _on_step(self, value) -> None:
        self._opacity = float(value)
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setOpacity(max(0.0, min(1.0, self._opacity)))
        p.drawPixmap(0, 0, self._snapshot)
        p.end()


def animate_dark_theme(app, theme_id: str, duration_ms: int = 210) -> None:
    """Aplica el tema nuevo una sola vez y realiza un crossfade fluido a 60 FPS."""
    visible_wins = [
        w for w in app.topLevelWidgets()
        if w.isWindow() and w.isVisible() and w.width() > 100 and w.height() > 100
    ]
    snapshots = []
    for win in visible_wins:
        try:
            snapshots.append((win, win.grab()))
        except Exception:
            pass

    apply_dark_theme(app, theme_id)

    for win, snap in snapshots:
        if not snap.isNull():
            overlay = _ThemeCrossfadeOverlay(win, snap, duration_ms=duration_ms)
            win._mei_theme_crossfade = overlay


def aplicar_barra_titulo_oscura(ventana):
    """Adapta la barra de título nativa de Windows al tema activo."""
    if (
        sys.platform != "win32"
        or ventana.windowFlags() & Qt.WindowType.FramelessWindowHint
    ):
        return

    try:
        dwmapi = ctypes.WinDLL("dwmapi")
        set_window_attribute = dwmapi.DwmSetWindowAttribute
        set_window_attribute.argtypes = (
            ctypes.c_void_p,
            ctypes.c_uint,
            ctypes.c_void_p,
            ctypes.c_uint,
        )
        set_window_attribute.restype = ctypes.c_long
        hwnd = ctypes.c_void_p(int(ventana.winId()))

        use_dark = 0 if is_light_color(THEME_DARK["background"]) else 1
        dark_mode = ctypes.c_int(use_dark)
        for attribute in (20, 19):
            result = set_window_attribute(
                hwnd,
                attribute,
                ctypes.byref(dark_mode),
                ctypes.sizeof(dark_mode),
            )
            if result == 0:
                break

        caption_color = ctypes.c_uint(
            _color_to_colorref(THEME_DARK["background"])
        )
        set_window_attribute(
            hwnd,
            35,
            ctypes.byref(caption_color),
            ctypes.sizeof(caption_color),
        )

        text_color = ctypes.c_uint(
            _color_to_colorref(THEME_DARK["titlebar_foreground"])
        )
        set_window_attribute(
            hwnd,
            36,
            ctypes.byref(text_color),
            ctypes.sizeof(text_color),
        )

        dwmapi.DwmFlush()
    except (AttributeError, OSError) as error:
        print(f"No se pudo aplicar el color de la barra de título: {error}")


class DarkTitleBarEventFilter(QObject):
    def eventFilter(self, watched, event):
        if (
            event.type() == QEvent.Type.Show
            and isinstance(watched, QWidget)
            and watched.isWindow()
            and not watched.windowFlags() & Qt.WindowType.FramelessWindowHint
        ):
            QTimer.singleShot(
                0,
                lambda window=watched: aplicar_barra_titulo_oscura(window),
            )
        return False


def instalar_filtro_barra_titulo(app):
    event_filter = DarkTitleBarEventFilter(app)
    app.installEventFilter(event_filter)
    app._mei_dark_title_bar_filter = event_filter


def cargar_fuente_custom():
    ruta_fuente = resource_path(os.path.join("recursos", "fuentes", "Milesdane.ttf"))
    if not os.path.isfile(ruta_fuente):
        print(f"No se encontró la fuente Milesdane: {ruta_fuente}")
        return QFont("Segoe UI", 36, QFont.Weight.Bold)

    font_id = QFontDatabase.addApplicationFont(ruta_fuente)
    familias = QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
    if not familias:
        print(f"No se pudo cargar la fuente Milesdane: {ruta_fuente}")
        return QFont("Segoe UI", 36, QFont.Weight.Bold)

    return QFont(familias[0], 36, QFont.Weight.Bold)


def obtener_ruta_cache():
    if getattr(sys, "frozen", False):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cache_dir = os.path.join(base_path, "cache")
    os.makedirs(cache_dir, exist_ok=True)
    return cache_dir


def descargar_caratula(url, callback):
    if not url:
        callback(None)
        return

    nombre_archivo = hashlib.md5(url.encode("utf-8")).hexdigest() + ".jpg"
    ruta_local = os.path.join(obtener_ruta_cache(), nombre_archivo)
    if os.path.exists(ruta_local):
        callback(ruta_local)
        return

    def descargar():
        try:
            request = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0"},
            )
            with urllib.request.urlopen(request, timeout=10) as response:
                image_data = response.read()
            with open(ruta_local, "wb") as image_file:
                image_file.write(image_data)
        except Exception as error:
            print(f"Error descargando carátula: {error}")
            callback(None)
            return
        callback(ruta_local)

    _cover_download_executor.submit(descargar)


def cargar_pixmap(ruta, tamaño=None):
    pixmap = QPixmap(ruta)
    if pixmap.isNull():
        return QPixmap()
    if tamaño is not None:
        return pixmap.scaled(
            tamaño,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    return pixmap