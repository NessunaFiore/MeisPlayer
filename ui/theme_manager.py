import os
from dataclasses import dataclass
from typing import Dict, Tuple

from PySide6.QtCore import QSettings

from meisplayer.ui.theme.palette import (
    DEFAULT_CUSTOM_PRIMARY,
    DEFAULT_CUSTOM_SECONDARY,
    LEGACY_THEME_MIGRATION,
    PRESET_PALETTES,
    ROSA_TULIPAN_COLORS,
    PaletteGenerator,
    normalize_hex,
)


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
    is_special: bool = False


class ThemeManager:
    DEFAULT_THEME_ID = "rosa_tulipan"
    CUSTOM_RGB_ID = "custom_rgb"

    def __init__(self):
        image_directory = os.path.join("recursos", "imagenes", "Temas")
        vinyl_directory = os.path.join(image_directory, "Tema vinyl")

        self._custom_primary = DEFAULT_CUSTOM_PRIMARY
        self._custom_secondary = DEFAULT_CUSTOM_SECONDARY

        self._themes: Dict[str, Theme] = {}
        for palette in PRESET_PALETTES:
            self._themes[palette.palette_id] = Theme(
                theme_id=palette.palette_id,
                name=palette.name,
                preview_path="",
                logo_decoration=palette.logo_decoration,
                colors=dict(palette.colors),
                layout="standard",
                is_special=False,
            )

        self._themes[self.CUSTOM_RGB_ID] = self._build_custom_rgb_theme(
            self._custom_primary,
            self._custom_secondary,
        )

        self._themes["vinyl"] = Theme(
            theme_id="vinyl",
            name="Vinil",
            preview_path=os.path.join(vinyl_directory, "Fondo vinil.png"),
            logo_decoration="music",
            colors={
                **ROSA_TULIPAN_COLORS,
                "background": "#181918",
                "surface": "#222422",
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
            is_special=True,
        )

        self._current_theme_id = self.DEFAULT_THEME_ID

    @classmethod
    def _build_custom_rgb_theme(cls, primary: str, secondary: str) -> Theme:
        p = normalize_hex(primary, DEFAULT_CUSTOM_PRIMARY)
        s = normalize_hex(secondary, DEFAULT_CUSTOM_SECONDARY)
        return Theme(
            theme_id=cls.CUSTOM_RGB_ID,
            name="Personalizado RGB",
            preview_path="",
            logo_decoration="music",
            colors=PaletteGenerator.from_primary_secondary(p, s),
            layout="standard",
            is_special=False,
        )

    @property
    def themes(self) -> Tuple[Theme, ...]:
        return tuple(self._themes.values())

    @property
    def current_theme_id(self) -> str:
        return self._current_theme_id

    @property
    def current_theme(self) -> Theme:
        return self.get_theme(self._current_theme_id)

    def get_custom_rgb(self) -> Tuple[str, str]:
        return self._custom_primary, self._custom_secondary

    def normalize_theme_id(self, theme_id: str) -> str:
        if not isinstance(theme_id, str):
            return self.DEFAULT_THEME_ID
        cleaned = theme_id.strip()
        if cleaned in LEGACY_THEME_MIGRATION:
            return LEGACY_THEME_MIGRATION[cleaned]
        return cleaned

    def get_theme(self, theme_id: str) -> Theme:
        if not isinstance(theme_id, str):
            raise ValueError(f"El identificador del tema no es válido: {theme_id}")
        resolved = self.normalize_theme_id(theme_id)
        try:
            return self._themes[resolved]
        except KeyError as error:
            raise ValueError(
                f"El tema solicitado no está disponible: {theme_id}"
            ) from error

    def load_selected_theme(self) -> Theme:
        settings = QSettings("MeiPlayer", "MeiPlayer")
        settings.sync()
        if settings.status() != QSettings.Status.NoError:
            raise OSError("No se pudo leer la preferencia del tema.")

        saved_primary = settings.value("custom_rgb_primary", DEFAULT_CUSTOM_PRIMARY)
        saved_secondary = settings.value("custom_rgb_secondary", DEFAULT_CUSTOM_SECONDARY)
        self._custom_primary = normalize_hex(str(saved_primary), DEFAULT_CUSTOM_PRIMARY)
        self._custom_secondary = normalize_hex(str(saved_secondary), DEFAULT_CUSTOM_SECONDARY)
        self._themes[self.CUSTOM_RGB_ID] = self._build_custom_rgb_theme(
            self._custom_primary,
            self._custom_secondary,
        )

        raw_theme_id = str(settings.value("theme_id", self.DEFAULT_THEME_ID) or self.DEFAULT_THEME_ID)
        migrated_id = self.normalize_theme_id(raw_theme_id)

        if migrated_id not in self._themes:
            migrated_id = self.DEFAULT_THEME_ID

        # Migración persistente de Pink Tulip (tema1) y Sweet Coffee (tema2)
        if migrated_id != raw_theme_id:
            settings.setValue("theme_id", migrated_id)
            settings.sync()

        theme = self.get_theme(migrated_id)
        self._current_theme_id = theme.theme_id
        return theme

    def select_theme(self, theme_id: str) -> Theme:
        theme = self.get_theme(theme_id)
        settings = QSettings("MeiPlayer", "MeiPlayer")
        settings.setValue("theme_id", theme.theme_id)
        settings.sync()
        if settings.status() != QSettings.Status.NoError:
            raise OSError("No se pudo guardar la preferencia del tema.")

        self._current_theme_id = theme.theme_id
        return theme

    def set_custom_rgb(
        self,
        primary_hex: str,
        secondary_hex: str,
        save: bool = True,
    ) -> Theme:
        self._custom_primary = normalize_hex(primary_hex, DEFAULT_CUSTOM_PRIMARY)
        self._custom_secondary = normalize_hex(secondary_hex, DEFAULT_CUSTOM_SECONDARY)
        theme = self._build_custom_rgb_theme(
            self._custom_primary,
            self._custom_secondary,
        )
        self._themes[self.CUSTOM_RGB_ID] = theme
        self._current_theme_id = self.CUSTOM_RGB_ID

        if save:
            settings = QSettings("MeiPlayer", "MeiPlayer")
            settings.setValue("custom_rgb_primary", self._custom_primary)
            settings.setValue("custom_rgb_secondary", self._custom_secondary)
            settings.setValue("theme_id", self.CUSTOM_RGB_ID)
            settings.sync()
            if settings.status() != QSettings.Status.NoError:
                raise OSError("No se pudo guardar la configuración RGB personalizada.")
        return theme

    def reset_custom_rgb(self) -> Theme:
        return self.set_custom_rgb(
            DEFAULT_CUSTOM_PRIMARY,
            DEFAULT_CUSTOM_SECONDARY,
            save=True,
        )

    def activate_theme(self, theme_id: str) -> Theme:
        theme = self.get_theme(theme_id)
        self._current_theme_id = theme.theme_id
        return theme


theme_manager = ThemeManager()