"""Paletas de color, generador RGB con contraste automático y bus de actualización en vivo."""

from dataclasses import dataclass
import re
from typing import Dict, Tuple

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor


HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")

# Colores por defecto para el modo personalizado RGB
DEFAULT_CUSTOM_PRIMARY = "#F044A8"
DEFAULT_CUSTOM_SECONDARY = "#16111B"

# Migración automática de los antiguos temas independientes
LEGACY_THEME_MIGRATION: Dict[str, str] = {
    "tema1": "rosa_tulipan",
    "pink_tulip": "rosa_tulipan",
    "tema2": "cafe_dulce",
    "sweet_coffee": "cafe_dulce",
}


def normalize_hex(value: str, fallback: str) -> str:
    raw = (value or "").strip()
    if raw and not raw.startswith("#"):
        raw = "#" + raw
    if HEX_RE.match(raw):
        return raw.upper()
    return fallback.upper()


def relative_luminance(hex_color: str) -> float:
    c = QColor(hex_color)
    if not c.isValid():
        return 0.0

    def _lin(channel: float) -> float:
        v = channel / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    return 0.2126 * _lin(c.red()) + 0.7152 * _lin(c.green()) + 0.0722 * _lin(c.blue())


def is_light_color(hex_color: str) -> bool:
    return relative_luminance(hex_color) > 0.42


def mix_colors(hex_a: str, hex_b: str, weight_b: float) -> str:
    """Mezcla dos colores: weight_b=0 devuelve hex_a, weight_b=1 devuelve hex_b."""
    a = QColor(hex_a)
    b = QColor(hex_b)
    w = max(0.0, min(1.0, float(weight_b)))
    r = int(round(a.red() * (1.0 - w) + b.red() * w))
    g = int(round(a.green() * (1.0 - w) + b.green() * w))
    bl = int(round(a.blue() * (1.0 - w) + b.blue() * w))
    return QColor(r, g, bl).name().upper()


def best_contrast_text(bg_hex: str, light_text: str = "#FFFFFF", dark_text: str = "#16161A") -> str:
    return dark_text if is_light_color(bg_hex) else light_text


@dataclass(frozen=True)
class ColorPalette:
    """Definición inmutable de una paleta de colores."""

    palette_id: str
    name: str
    description: str
    primary: str
    secondary: str
    colors: Dict[str, str]
    logo_decoration: str = "music"

    @property
    def is_light(self) -> bool:
        return is_light_color(self.colors.get("background", "#120913"))


class PaletteGenerator:
    """Genera un diccionario completo de tokens de color a partir de Primario y Secundario."""

    @classmethod
    def from_primary_secondary(
        cls,
        primary_hex: str,
        secondary_hex: str,
    ) -> Dict[str, str]:
        primary = normalize_hex(primary_hex, DEFAULT_CUSTOM_PRIMARY)
        bg = normalize_hex(secondary_hex, DEFAULT_CUSTOM_SECONDARY)
        light = is_light_color(bg)

        if light:
            fg = "#1A1A1F"
            sec_text = "#565662"
            surface = mix_colors(bg, "#FFFFFF", 0.45)
            sidebar = mix_colors(bg, "#000000", 0.05)
            song_panel = mix_colors(bg, "#FFFFFF", 0.55)
            action_bar = mix_colors(bg, "#FFFFFF", 0.35)
            field = mix_colors(bg, "#FFFFFF", 0.65)
            hover = mix_colors(bg, primary, 0.14)
            button = mix_colors(bg, "#000000", 0.06)
            button_active = mix_colors(bg, primary, 0.22)
            track = mix_colors(bg, "#000000", 0.12)
            outline = mix_colors(bg, "#000000", 0.20)
            input_border = mix_colors(bg, primary, 0.38)
            button_border = mix_colors(bg, "#000000", 0.22)
            accent_hover = mix_colors(primary, "#000000", 0.14)
            nav_selected = mix_colors(bg, primary, 0.22)
            nav_selected_fg = best_contrast_text(nav_selected)
            table_alt = mix_colors(song_panel, "#000000", 0.03)
            table_grid = mix_colors(bg, "#000000", 0.14)
            table_header = mix_colors(bg, "#000000", 0.07)
            subtitle = "#454552"
            success = "#2E8B57"
            error = "#C93B4B"
        else:
            fg = "#F4F2F7"
            sec_text = mix_colors(fg, bg, 0.36)
            surface = mix_colors(bg, "#FFFFFF", 0.06)
            sidebar = mix_colors(bg, "#FFFFFF", 0.035)
            song_panel = mix_colors(bg, "#FFFFFF", 0.045)
            action_bar = mix_colors(bg, "#FFFFFF", 0.055)
            field = mix_colors(bg, "#FFFFFF", 0.08)
            hover = mix_colors(bg, primary, 0.20)
            button = mix_colors(bg, "#FFFFFF", 0.10)
            button_active = mix_colors(bg, primary, 0.32)
            track = mix_colors(bg, "#FFFFFF", 0.14)
            outline = mix_colors(bg, primary, 0.42)
            input_border = mix_colors(bg, primary, 0.46)
            button_border = mix_colors(bg, primary, 0.42)
            accent_hover = mix_colors(primary, "#FFFFFF", 0.18)
            nav_selected = mix_colors(bg, primary, 0.34)
            nav_selected_fg = best_contrast_text(nav_selected)
            table_alt = mix_colors(song_panel, "#FFFFFF", 0.04)
            table_grid = mix_colors(bg, "#FFFFFF", 0.16)
            table_header = mix_colors(bg, "#FFFFFF", 0.09)
            subtitle = mix_colors(fg, bg, 0.22)
            success = "#4CAF78"
            error = "#F06483"

        accent_fg = best_contrast_text(primary)
        titlebar_fg = best_contrast_text(bg)

        return {
            "background": bg,
            "surface": surface,
            "foreground": fg,
            "secondary": sec_text,
            "hover": hover,
            "field": field,
            "button": button,
            "button_active": button_active,
            "track": track,
            "outline": outline,
            "accent": primary,
            "icon": primary if not light else fg,
            "subtitle": subtitle,
            "titlebar_foreground": titlebar_fg,
            "success": success,
            "error": error,
            "sidebar": sidebar,
            "song_panel": song_panel,
            "action_bar": action_bar,
            "input_border": input_border,
            "button_border": button_border,
            "accent_foreground": accent_fg,
            "accent_hover": accent_hover,
            "nav_selected": nav_selected,
            "nav_selected_foreground": nav_selected_fg,
            "table_background": song_panel,
            "table_alternate": table_alt,
            "table_grid": table_grid,
            "table_selection": nav_selected,
            "table_header": table_header,
            "check_mark": accent_fg,
        }


# ============================================================================
# Las 4 paletas predeterminadas del Hito 8
# ============================================================================

ROSA_TULIPAN_COLORS: Dict[str, str] = {
    "background": "#120913",
    "surface": "#1B0D1D",
    "foreground": "#F8EAF4",
    "secondary": "#BDA9BB",
    "hover": "#35172F",
    "field": "#1D0D1D",
    "button": "#2A1027",
    "button_active": "#4A1841",
    "track": "#35172F",
    "outline": "#81265F",
    "accent": "#F044A8",
    "icon": "#F044A8",
    "subtitle": "#D8C6D4",
    "titlebar_foreground": "#F0F0F2",
    "success": "#A83D82",
    "error": "#F06483",
    "sidebar": "#1B0B1C",
    "song_panel": "#170A18",
    "action_bar": "#1A0B1B",
    "input_border": "#6E2454",
    "button_border": "#7D285F",
    "accent_foreground": "#21091B",
    "accent_hover": "#FF68BC",
    "nav_selected": "#571445",
    "nav_selected_foreground": "#FFFFFF",
    "table_background": "#170A18",
    "table_alternate": "#1D0D1D",
    "table_grid": "#3B1A34",
    "table_selection": "#571445",
    "table_header": "#281127",
    "check_mark": "#202127",
}

CAFE_DULCE_COLORS: Dict[str, str] = {
    **ROSA_TULIPAN_COLORS,
    "background": "#472D23",
    "surface": "#52352A",
    "foreground": "#F4CBBB",
    "secondary": "#D89591",
    "hover": "#754C40",
    "field": "#432C23",
    "button": "#6B433B",
    "button_active": "#9D6161",
    "track": "#5D392E",
    "outline": "#D2938E",
    "accent": "#E19094",
    "icon": "#F4CBBB",
    "subtitle": "#F4CBBB",
    "titlebar_foreground": "#F4CBBB",
    "success": "#B97A6D",
    "error": "#D97876",
    "sidebar": "#492C22",
    "song_panel": "#39231B",
    "action_bar": "#6D423B",
    "input_border": "#C98986",
    "button_border": "#D2938E",
    "accent_foreground": "#4A2A22",
    "accent_hover": "#F0AAA5",
    "nav_selected": "#9D6161",
    "nav_selected_foreground": "#FFF4EB",
    "table_background": "#39231B",
    "table_alternate": "#332019",
    "table_grid": "#765044",
    "table_selection": "#6B433B",
    "table_header": "#3B251D",
    "check_mark": "#4A2A22",
}

ESCALA_BLANCOS_COLORS: Dict[str, str] = {
    "background": "#F4F5F7",
    "surface": "#FFFFFF",
    "foreground": "#18191D",
    "secondary": "#5B606B",
    "hover": "#E6E8EE",
    "field": "#FFFFFF",
    "button": "#E9ECF2",
    "button_active": "#D6DBE5",
    "track": "#D8DCE4",
    "outline": "#C4C9D4",
    "accent": "#2E333D",
    "icon": "#2E333D",
    "subtitle": "#4C515C",
    "titlebar_foreground": "#18191D",
    "success": "#2D7A4D",
    "error": "#C93B4B",
    "sidebar": "#EAEDF2",
    "song_panel": "#FFFFFF",
    "action_bar": "#EDF0F5",
    "input_border": "#BFC5D1",
    "button_border": "#C4C9D4",
    "accent_foreground": "#FFFFFF",
    "accent_hover": "#434A57",
    "nav_selected": "#D7DCE6",
    "nav_selected_foreground": "#18191D",
    "table_background": "#FFFFFF",
    "table_alternate": "#F7F8FA",
    "table_grid": "#DFE3EB",
    "table_selection": "#D7DCE6",
    "table_header": "#EAEDF2",
    "check_mark": "#FFFFFF",
}

ESCALA_NEGROS_COLORS: Dict[str, str] = {
    "background": "#0E0E10",
    "surface": "#17171B",
    "foreground": "#F2F2F5",
    "secondary": "#9E9EA8",
    "hover": "#26262C",
    "field": "#1A1A1F",
    "button": "#222228",
    "button_active": "#34343D",
    "track": "#2A2A32",
    "outline": "#3F3F4A",
    "accent": "#E4E4EA",
    "icon": "#E4E4EA",
    "subtitle": "#B8B8C2",
    "titlebar_foreground": "#F2F2F5",
    "success": "#4CAF78",
    "error": "#E05D6F",
    "sidebar": "#131316",
    "song_panel": "#151519",
    "action_bar": "#1A1A1F",
    "input_border": "#444450",
    "button_border": "#3F3F4A",
    "accent_foreground": "#0E0E10",
    "accent_hover": "#FFFFFF",
    "nav_selected": "#2D2D35",
    "nav_selected_foreground": "#FFFFFF",
    "table_background": "#151519",
    "table_alternate": "#1B1B20",
    "table_grid": "#2D2D36",
    "table_selection": "#2D2D35",
    "table_header": "#1F1F26",
    "check_mark": "#0E0E10",
}

PRESET_PALETTES: Tuple[ColorPalette, ...] = (
    ColorPalette(
        palette_id="rosa_tulipan",
        name="Rosa tulipán",
        description="Paleta oscura con acentos magenta y violeta.",
        primary="#F044A8",
        secondary="#120913",
        colors=ROSA_TULIPAN_COLORS,
        logo_decoration="music",
    ),
    ColorPalette(
        palette_id="cafe_dulce",
        name="Café dulce",
        description="Tonos cálidos de café y crema suave.",
        primary="#E19094",
        secondary="#472D23",
        colors=CAFE_DULCE_COLORS,
        logo_decoration="flower",
    ),
    ColorPalette(
        palette_id="escala_blancos",
        name="Escala de blancos",
        description="Interfaz clara, limpia y de alto contraste.",
        primary="#2E333D",
        secondary="#F4F5F7",
        colors=ESCALA_BLANCOS_COLORS,
        logo_decoration="music",
    ),
    ColorPalette(
        palette_id="escala_negros",
        name="Escala de negros",
        description="Minimalismo oscuro en tonos carbón y grafito.",
        primary="#E4E4EA",
        secondary="#0E0E10",
        colors=ESCALA_NEGROS_COLORS,
        logo_decoration="music",
    ),
)


class LiveThemeBus(QObject):
    """Notifica en vivo a todos los widgets cuando cambia la paleta o el RGB."""

    theme_changed = Signal(str)  # theme_id activo


live_theme_bus = LiveThemeBus()