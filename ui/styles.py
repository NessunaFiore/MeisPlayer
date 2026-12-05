#styles.py 
import hashlib
import os
import sys
import urllib.request
import ctypes
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QEvent, QObject, QSettings, Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase, QPixmap
from PySide6.QtWidgets import QWidget

from ui.theme_manager import theme_manager

THEME_DARK = dict(theme_manager.get_theme("tema1").colors)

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


def apply_dark_theme(app, theme_id="tema1"):
    global _fuente_interfaz_actual
    theme = theme_manager.activate_theme(theme_id)
    THEME_DARK.clear()
    THEME_DARK.update(theme.colors)
    if theme_id in ("tema1", "tema2"):
        font_family = (
            cargar_fuente_minecraft()
            if obtener_fuente_seleccionada() == FUENTE_MINECRAFT
            else "Segoe UI"
        )
    else:
        font_family = "Segoe UI"
    _fuente_interfaz_actual = font_family
    app.setStyle("Fusion")
    app.setStyleSheet(
        f"""
        QWidget {{
            background-color: {THEME_DARK["background"]};
            color: {THEME_DARK["foreground"]};
            font-family: "{font_family}";
            font-size: 10pt;
        }}
        QFrame#sidebar {{
            background-color: {THEME_DARK["sidebar"]};
            border-right: 1px solid {THEME_DARK["outline"]};
        }}
        QFrame#songPanel {{
            background-color: {THEME_DARK["song_panel"]};
            border: 1px solid {THEME_DARK["outline"]};
            border-radius: 14px;
        }}
        QFrame#actionBar {{
            background-color: {THEME_DARK["action_bar"]};
            border: 1px solid {THEME_DARK["accent"]};
            border-radius: 12px;
        }}
        QLineEdit, QComboBox {{
            background-color: {THEME_DARK["field"]};
            border: 1px solid {THEME_DARK["input_border"]};
            border-radius: 10px;
            padding: 9px 12px;
            selection-background-color: {THEME_DARK["accent"]};
        }}
        QComboBox::drop-down {{ border: 0; padding-right: 7px; }}
        QComboBox QAbstractItemView {{
            background-color: {THEME_DARK["field"]};
            selection-background-color: {THEME_DARK["button_active"]};
            border: 1px solid {THEME_DARK["outline"]};
        }}
        QPushButton {{
            background-color: {THEME_DARK["button"]};
            border: 1px solid {THEME_DARK["button_border"]};
            border-radius: 10px;
            padding: 9px 13px;
        }}
        QPushButton:hover {{ background-color: {THEME_DARK["button_active"]}; }}
        QPushButton:disabled {{ color: {THEME_DARK["secondary"]}; }}
        QPushButton#primaryButton {{
            background-color: {THEME_DARK["accent"]};
            color: {THEME_DARK["accent_foreground"]};
            border: 1px solid {THEME_DARK["accent"]};
            font-weight: 700;
        }}
        QPushButton#primaryButton:hover {{
            background-color: {THEME_DARK["accent_hover"]};
        }}
        QToolButton#navButton {{
            background-color: transparent;
            border: 1px solid transparent;
            border-radius: 12px;
            padding: 4px 2px;
            font-size: 9pt;
        }}
        QToolButton#navButton:hover {{
            background-color: {THEME_DARK["hover"]};
            border-color: {THEME_DARK["input_border"]};
        }}
        QToolButton#navButton:checked {{
            background-color: {THEME_DARK["nav_selected"]};
            border-color: {THEME_DARK["accent"]};
            color: {THEME_DARK["nav_selected_foreground"]};
        }}
        QListView {{
            font-family: "{font_family}";
            background-color: transparent;
            border: none;
            outline: 0;
            padding: 3px 8px;
        }}
        QTableWidget {{
            background-color: {THEME_DARK["table_background"]};
            alternate-background-color: {THEME_DARK["table_alternate"]};
            border: 1px solid {THEME_DARK["outline"]};
            border-radius: 10px;
            gridline-color: {THEME_DARK["table_grid"]};
            selection-background-color: {THEME_DARK["table_selection"]};
        }}
        QHeaderView::section {{
            background-color: {THEME_DARK["table_header"]};
            color: {THEME_DARK["foreground"]};
            border: none;
            border-bottom: 1px solid {THEME_DARK["outline"]};
            padding: 8px;
            font-weight: 700;
        }}
        QScrollBar:vertical {{
            background-color: {THEME_DARK["track"]};
            width: 12px;
            margin: 2px;
            border-radius: 5px;
        }}
        QScrollBar::handle:vertical {{
            background-color: {THEME_DARK["accent"]};
            min-height: 28px;
            border-radius: 5px;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}
        QToolTip {{
            background-color: {THEME_DARK["field"]};
            color: {THEME_DARK["foreground"]};
            border: 1px solid {THEME_DARK["outline"]};
        }}
        """
    )


def aplicar_barra_titulo_oscura(ventana):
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

        dark_mode = ctypes.c_int(1)
        dark_mode_result = None
        for attribute in (20, 19):
            dark_mode_result = set_window_attribute(
                hwnd,
                attribute,
                ctypes.byref(dark_mode),
                ctypes.sizeof(dark_mode),
            )
            if dark_mode_result == 0:
                break
        if dark_mode_result != 0:
            print(
                "No se pudo activar el modo oscuro de la barra de título: "
                f"HRESULT 0x{dark_mode_result & 0xFFFFFFFF:08X}"
            )

        caption_color = ctypes.c_uint(
            _color_to_colorref(THEME_DARK["background"])
        )
        caption_result = set_window_attribute(
            hwnd,
            35,
            ctypes.byref(caption_color),
            ctypes.sizeof(caption_color),
        )
        if caption_result != 0:
            print(
                "Windows rechazó el color de la barra de título: "
                f"HRESULT 0x{caption_result & 0xFFFFFFFF:08X}"
            )

        text_color = ctypes.c_uint(
            _color_to_colorref(THEME_DARK["titlebar_foreground"])
        )
        text_result = set_window_attribute(
            hwnd,
            36,
            ctypes.byref(text_color),
            ctypes.sizeof(text_color),
        )
        if text_result != 0:
            print(
                "Windows rechazó el color del texto de la barra de título: "
                f"HRESULT 0x{text_result & 0xFFFFFFFF:08X}"
            )

        dwmapi.DwmFlush()
    except (AttributeError, OSError) as error:
        print(f"No se pudo aplicar la barra de título oscura: {error}")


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
