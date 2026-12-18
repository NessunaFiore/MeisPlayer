"""Registro POO de proveedores de streaming y estado habilitado en Configuración."""

from dataclasses import dataclass
from typing import Dict, List, Optional

from PySide6.QtCore import QObject, QSettings, Signal

from meisplayer.streaming.base import StreamingProvider
from meisplayer.streaming.ytmusic_provider import YouTubeMusicProvider


@dataclass
class ProviderEntry:
    provider: StreamingProvider
    enabled: bool
    implemented: bool = True


class ProviderRegistry(QObject):
    """
    Administra los proveedores de streaming:
    - YouTubeMusicProvider (principal, activo por defecto).
    - Estructura preparada para AudiusProvider, JamendoProvider y SoundCloudProvider.
    """

    providers_changed = Signal()

    FUTURE_PROVIDERS = ()

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._entries: Dict[str, ProviderEntry] = {}
        self._active_provider_id: str = "ytmusic"

        yt_provider = YouTubeMusicProvider()
        self.register_provider(yt_provider, enabled=True, implemented=True)

        self._load_preferences()

    def register_provider(
        self,
        provider: StreamingProvider,
        enabled: bool = True,
        implemented: bool = True,
    ) -> None:
        self._entries[provider.provider_id] = ProviderEntry(
            provider=provider,
            enabled=bool(enabled) and implemented,
            implemented=implemented,
        )

    def _load_preferences(self) -> None:
        settings = QSettings("MeiPlayer", "MeiPlayer")
        settings.sync()

        for pid, entry in self._entries.items():
            if not entry.implemented:
                entry.enabled = False
                continue
            default_on = pid == "ytmusic"
            raw = settings.value(f"streaming_provider_{pid}_enabled", default_on)
            if isinstance(raw, str):
                entry.enabled = raw.strip().lower() in ("1", "true", "yes", "on")
            else:
                entry.enabled = bool(raw)

        enabled_list = self.enabled_providers()
        if enabled_list:
            saved_active = str(settings.value("streaming_active_provider", enabled_list[0].provider_id) or "")
            if any(p.provider_id == saved_active for p in enabled_list):
                self._active_provider_id = saved_active
            else:
                self._active_provider_id = enabled_list[0].provider_id
        else:
            self._active_provider_id = "ytmusic"

    def _save_preferences(self) -> None:
        settings = QSettings("MeiPlayer", "MeiPlayer")
        for pid, entry in self._entries.items():
            if entry.implemented:
                settings.setValue(f"streaming_provider_{pid}_enabled", entry.enabled)
        settings.setValue("streaming_active_provider", self._active_provider_id)
        settings.sync()

    def all_entries(self) -> List[ProviderEntry]:
        return list(self._entries.values())

    def enabled_providers(self) -> List[StreamingProvider]:
        return [
            e.provider
            for e in self._entries.values()
            if e.enabled and e.implemented and e.provider.is_available()
        ]

    def set_provider_enabled(self, provider_id: str, enabled: bool) -> None:
        entry = self._entries.get(provider_id)
        if entry is None or not entry.implemented:
            return
        entry.enabled = bool(enabled)
        enabled_list = self.enabled_providers()
        if enabled_list and self._active_provider_id not in {p.provider_id for p in enabled_list}:
            self._active_provider_id = enabled_list[0].provider_id
        self._save_preferences()
        self.providers_changed.emit()

    def set_active_provider(self, provider_id: str) -> None:
        entry = self._entries.get(provider_id)
        if entry is None or not entry.implemented:
            return
        if not entry.enabled:
            entry.enabled = True
        self._active_provider_id = provider_id
        self._save_preferences()
        self.providers_changed.emit()

    def get_provider(self, provider_id: str) -> Optional[StreamingProvider]:
        entry = self._entries.get(provider_id)
        return entry.provider if entry is not None else None

    def active_provider(self) -> StreamingProvider:
        enabled_list = self.enabled_providers()
        for p in enabled_list:
            if p.provider_id == self._active_provider_id:
                return p
        if enabled_list:
            self._active_provider_id = enabled_list[0].provider_id
            return enabled_list[0]
        return self._entries["ytmusic"].provider

    def refresh_all_sessions(self) -> None:
        for entry in self._entries.values():
            if entry.implemented:
                entry.provider.refresh_session()


class _PlaceholderProvider(StreamingProvider):
    """Estructura base reservada para futuros proveedores (Audius, Jamendo, SoundCloud)."""

    def __init__(self, provider_id: str, display_name: str, description: str) -> None:
        self.provider_id = provider_id
        self.display_name = display_name
        self.description = description
        self.terms_url = ""

    def is_available(self) -> bool:
        return False

    def get_home_sections(self, authenticated: bool = False) -> List[StreamingSection]:
        return []

    def search_tracks(self, query: str, limit: int = 20) -> List[StreamingTrack]:
        return []

    def get_radio_tracks(self, seed_track: StreamingTrack, limit: int = 20) -> List[StreamingTrack]:
        return []

    def resolve_stream_url(self, track: StreamingTrack, force_refresh: bool = False) -> str:
        raise RuntimeError(f"El proveedor '{self.display_name}' aún no está implementado.")


provider_registry = ProviderRegistry()