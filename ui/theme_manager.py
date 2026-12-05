import os
from dataclasses import dataclass

from PySide6.QtCore import QSettings


THEME1_COLORS = {
    "background": "#120913",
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
    "splash_outline_top": "#F9FCFF",
    "splash_outline_high": "#8997A7",
    "splash_outline_mid": "#E9EEF2",
    "splash_outline_low": "#626D79",
    "splash_outline_bottom": "#D9E0E7",
    "splash_progress_start": "#D62F91",
    "splash_progress_highlight": "#FF76C8",
    "splash_progress_end": "#D62F91",
}

THEME2_COLORS = {
    **THEME1_COLORS,
    "background": "#472D23",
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
    "splash_outline_top": "#FFE9DF",
    "splash_outline_high": "#D99993",
    "splash_outline_mid": "#F6D4C9",
    "splash_outline_low": "#B96E68",
    "splash_outline_bottom": "#EBC1B5",
    "splash_progress_start": "#D77D79",
    "splash_progress_highlight": "#F3B1A9",
    "splash_progress_end": "#D77D79",
}


@dataclass(frozen=True)
class Theme:
    theme_id: str
    name: str
    preview_path: str
    logo_decoration: str
    colors: dict
    layout: str = "standard"
    background_path: str = ""
    record_path: str = ""
    album_placeholder_path: str = ""


class ThemeManager:
    def __init__(self):
        image_directory = os.path.join("recursos", "imagenes", "Temas")
        vinyl_directory = os.path.join(image_directory, "Tema vinyl")
        self._themes = {
            "tema1": Theme(
                theme_id="tema1",
                name="Pink Tulip",
                preview_path=os.path.join(image_directory, "tema1.png"),
                logo_decoration="music",
                colors=dict(THEME1_COLORS),
            ),
            "tema2": Theme(
                theme_id="tema2",
                name="Sweet Coffee",
                preview_path=os.path.join(image_directory, "tema2.png"),
                logo_decoration="flower",
                colors=dict(THEME2_COLORS),
            ),
            "vinyl": Theme(
                theme_id="vinyl",
                name="Vinil",
                preview_path=os.path.join(vinyl_directory, "Fondo vinil.png"),
                logo_decoration="music",
                colors={
                    **THEME1_COLORS,
                    "background": "#181918",
                    "foreground": "#F1EFE8",
                    "secondary": "#C0BEB6",
                    "hover": "#333532",
                    "field": "#242624",
                    "button": "#30322F",
                    "button_active": "#474A45",
                    "track": "#343733",
                    "outline": "#666A63",
                    "accent": "#D2C38F",
                    "icon": "#E0D3A5",
                    "subtitle": "#E0DCCF",
                    "titlebar_foreground": "#F1EFE8",
                    "sidebar": "#202220",
                    "song_panel": "#202220",
                    "action_bar": "#282A27",
                    "input_border": "#777B73",
                    "button_border": "#777B73",
                    "accent_foreground": "#24231D",
                    "accent_hover": "#E4D6A6",
                    "nav_selected": "#494A40",
                    "nav_selected_foreground": "#FFFFFF",
                    "table_background": "#202220",
                    "table_alternate": "#282A27",
                    "table_grid": "#454841",
                    "table_selection": "#494A40",
                    "table_header": "#30322F",
                },
                layout="vinyl",
                background_path=os.path.join(vinyl_directory, "Fondo vinil.png"),
                record_path=os.path.join(vinyl_directory, "vinyl.png"),
                album_placeholder_path=os.path.join(
                    vinyl_directory,
                    "portada album.png",
                ),
            ),
        }
        self._current_theme_id = "tema1"

    @property
    def themes(self):
        return tuple(self._themes.values())

    @property
    def current_theme_id(self):
        return self._current_theme_id

    @property
    def current_theme(self):
        return self.get_theme(self._current_theme_id)

    def get_theme(self, theme_id):
        if not isinstance(theme_id, str):
            raise ValueError(f"El identificador del tema no es válido: {theme_id}")
        try:
            return self._themes[theme_id]
        except KeyError as error:
            raise ValueError(
                f"El tema solicitado no está disponible: {theme_id}"
            ) from error

    def load_selected_theme(self):
        settings = QSettings("MeiPlayer", "MeiPlayer")
        settings.sync()
        if settings.status() != QSettings.Status.NoError:
            raise OSError("No se pudo leer la preferencia del tema.")

        theme_id = settings.value("theme_id", "tema1")
        theme = self.get_theme(theme_id)
        self._current_theme_id = theme.theme_id
        return theme

    def select_theme(self, theme_id):
        theme = self.get_theme(theme_id)
        settings = QSettings("MeiPlayer", "MeiPlayer")
        settings.setValue("theme_id", theme.theme_id)
        settings.sync()
        if settings.status() != QSettings.Status.NoError:
            raise OSError("No se pudo guardar la preferencia del tema.")

        self._current_theme_id = theme.theme_id
        return theme

    def activate_theme(self, theme_id):
        theme = self.get_theme(theme_id)
        self._current_theme_id = theme.theme_id
        return theme


theme_manager = ThemeManager()
