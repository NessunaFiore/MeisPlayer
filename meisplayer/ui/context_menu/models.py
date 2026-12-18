"""Modelos e interfaz POO para el menú contextual universal de canciones."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, List, Optional

from meisplayer.library.tags import TrackInfo


class MenuSource(str, Enum):
    """Origen desde donde se abrió el menú contextual."""

    LIBRARY = "library"
    ALBUM = "album"
    ARTIST = "artist"
    PLAYLIST = "playlist"
    FAVORITES = "favorites"
    QUEUE = "queue"
    NOW_PLAYING = "now_playing"
    MINI_PLAYER = "mini_player"
    WEB_SEARCH = "web_search"
    DOWNLOAD_HISTORY = "download_history"
    EXPLORE = "explore"


class MenuGroup(str, Enum):
    """Grupos ordenados del menú separados por divisores."""

    PLAYBACK = "playback"
    COLLECTION = "collection"
    ACTIONS = "actions"
    INFO = "info"
    HISTORY = "history"


GROUP_ORDER: List[MenuGroup] = [
    MenuGroup.PLAYBACK,
    MenuGroup.COLLECTION,
    MenuGroup.ACTIONS,
    MenuGroup.INFO,
    MenuGroup.HISTORY,
]


@dataclass
class MenuSubItem:
    """Elemento de un submenú (por ejemplo, cada playlist en 'Añadir a playlist')."""

    label: str
    icon_name: str = ""
    enabled: bool = True
    is_separator: bool = False
    callback: Optional[Callable[[], None]] = None


@dataclass
class MenuContext:
    """Describe la canción, su origen y los servicios disponibles al ejecutar una acción."""

    track: TrackInfo
    source: MenuSource
    main_window: Any
    player_page: Any
    playlist_service: Any
    favorites_service: Any
    toast: Callable[[str], None]
    playlist_id: Optional[str] = None
    queue_index: Optional[int] = None
    row_tracks: List[TrackInfo] = field(default_factory=list)
    row_index: int = -1
    history_entry: Any = None
    raw_item: Optional[dict] = None

    @property
    def is_downloaded(self) -> bool:
        import os

        if self.track.is_local and self.track.path and os.path.isfile(self.track.path):
            return True
        if self.history_entry is not None:
            fp = getattr(self.history_entry, "file_path", "")
            if fp and os.path.isfile(fp):
                return True
        return False


class MenuAction(ABC):
    """
    Interfaz base para toda acción del menú contextual.

    Agregar una opción nueva en el futuro consiste únicamente en crear una
    subclase de MenuAction y registrarla en ContextMenuService.
    """

    action_id: str = ""
    group: MenuGroup = MenuGroup.INFO
    order: int = 100

    @abstractmethod
    def is_visible(self, ctx: MenuContext) -> bool:
        """Indica si esta opción aplica al contexto actual."""

    def is_enabled(self, ctx: MenuContext) -> bool:
        """Indica si la opción está habilitada o solo informativa."""
        return True

    @abstractmethod
    def get_label(self, ctx: MenuContext) -> str:
        """Etiqueta visible de la acción."""

    def get_icon(self, ctx: MenuContext) -> str:
        """Nombre lógico o glifo del icono."""
        return ""

    def get_tooltip(self, ctx: MenuContext) -> str:
        """Explicación opcional cuando la acción está deshabilitada."""
        return ""

    def get_submenu(self, ctx: MenuContext) -> Optional[List[MenuSubItem]]:
        """Si devuelve una lista, la opción despliega un submenú lateral."""
        return None

    def execute(self, ctx: MenuContext) -> None:
        """Ejecuta la acción sobre el contexto."""
        return None