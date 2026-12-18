"""Interfaz común POO y modelos para proveedores de streaming."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional

from meisplayer.library.tags import TrackInfo


@dataclass
class StreamingTrack:
    """Representa una pista obtenida desde un proveedor de streaming."""

    track_id: str
    title: str
    artist: str
    provider_id: str
    url: str
    album: str = ""
    duration_s: float = 0.0
    duration_str: str = ""
    cover_url: str = ""
    ytmusic_id: str = ""

    def to_track_info(self) -> TrackInfo:
        """Convierte la pista de streaming a TrackInfo sin marcarla como descargada."""
        return TrackInfo(
            path=self.url,
            title=self.title,
            artist=self.artist,
            album=self.album,
            duration_s=float(self.duration_s or 0.0),
            source_type="streaming",
            ytmusic_id=self.ytmusic_id or (self.track_id if self.provider_id == "ytmusic" else ""),
            cover_url=self.cover_url,
            stream_url="",
        )


@dataclass
class StreamingSection:
    """Sección horizontal de contenido en la pestaña Explorar."""

    section_id: str
    title: str
    tracks: List[StreamingTrack] = field(default_factory=list)
    subtitle: str = ""


class StreamingProvider(ABC):
    """Interfaz común que deben implementar todos los proveedores de streaming."""

    provider_id: str = ""
    display_name: str = ""
    description: str = ""
    terms_url: str = ""

    @abstractmethod
    def is_available(self) -> bool:
        """Indica si el proveedor tiene sus dependencias/conexión listas."""

    @abstractmethod
    def get_home_sections(self, authenticated: bool = False) -> List[StreamingSection]:
        """Devuelve secciones (Inicio recomendado, Mixes, Novedades, Tendencias, Género/Ánimo)."""

    @abstractmethod
    def search_tracks(self, query: str, limit: int = 20) -> List[StreamingTrack]:
        """Busca pistas de streaming a partir de una consulta."""

    @abstractmethod
    def get_radio_tracks(self, seed_track: StreamingTrack, limit: int = 20) -> List[StreamingTrack]:
        """Devuelve pistas relacionadas / radio a partir de una canción."""

    @abstractmethod
    def resolve_stream_url(self, track: StreamingTrack, force_refresh: bool = False) -> str:
        """Resuelve la URL directa del flujo de audio sin descargar ni guardar en biblioteca."""

    def get_mood_or_genre_tracks(self, category: str, limit: int = 15) -> List[StreamingTrack]:
        """Consulta pistas por género o estado de ánimo (por defecto delega a búsqueda)."""
        return self.search_tracks(category, limit=limit)

    def refresh_session(self) -> None:
        """Permite refrescar credenciales/cookies cuando cambia la sesión del usuario."""
        return None

    def get_terms_notice(self) -> str:
        """Aviso breve sobre el origen del contenido y términos del proveedor."""
        return f"{self.display_name}: contenido servido desde su plataforma de origen."