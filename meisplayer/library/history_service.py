"""Servicio persistente de historial de descargas con migración y filtros."""

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import json
import os
import uuid
from typing import List, Optional

from PySide6.QtCore import QObject, Signal

from meisplayer.core.paths import app_data_dir


@dataclass
class DownloadHistoryEntry:
    """Representa una descarga registrada en el historial."""

    entry_id: str
    title: str
    artist: str
    downloaded_at: str  # ISO 8601
    audio_format: str
    status: str  # "completed" | "failed"
    source_url: str = ""
    file_path: str = ""
    cover_url: str = ""
    error_reason: str = ""
    ytmusic_id: str = ""
    origin: str = "url"  # "url" | "web_search" | "migrated"

    @property
    def file_missing(self) -> bool:
        """True si la descarga se completó con ruta en disco pero ya no existe."""
        if self.status != "completed":
            return False
        if not self.file_path:
            return False
        return not os.path.isfile(self.file_path)

    @property
    def effective_status(self) -> str:
        if self.file_missing:
            return "missing"
        return self.status

    @classmethod
    def from_dict(cls, data: dict) -> "DownloadHistoryEntry":
        return cls(
            entry_id=str(data.get("entry_id") or uuid.uuid4().hex),
            title=str(data.get("title") or "Sin título"),
            artist=str(data.get("artist") or "Desconocido"),
            downloaded_at=str(
                data.get("downloaded_at") or datetime.now().isoformat(timespec="seconds")
            ),
            audio_format=str(data.get("audio_format") or "mp3"),
            status=str(data.get("status") or "completed"),
            source_url=str(data.get("source_url") or ""),
            file_path=str(data.get("file_path") or ""),
            cover_url=str(data.get("cover_url") or ""),
            error_reason=str(data.get("error_reason") or ""),
            ytmusic_id=str(data.get("ytmusic_id") or ""),
            origin=str(data.get("origin") or "url"),
        )


class DownloadHistoryService(QObject):
    """
    Administra el historial de descargas persistente.

    - Migra automáticamente el antiguo historial.json sin perder registros.
    - Solo registra descargas reales (por URL o búsqueda web); nunca streaming.
    - Ofrece búsqueda, filtros por fecha/artista/estado y ordenamiento.
    """

    changed = Signal()

    def __init__(
        self,
        storage_path: Optional[str] = None,
        legacy_path: Optional[str] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._storage_path = storage_path or os.path.join(
            app_data_dir(), "download_history.json"
        )
        self._legacy_path = legacy_path
        self._entries: List[DownloadHistoryEntry] = []
        self._load_and_migrate()

    @property
    def entries(self) -> List[DownloadHistoryEntry]:
        return list(self._entries)

    def _load_and_migrate(self) -> None:
        loaded_existing = False
        if os.path.isfile(self._storage_path):
            try:
                with open(self._storage_path, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                if isinstance(raw, list):
                    self._entries = [
                        DownloadHistoryEntry.from_dict(item)
                        for item in raw
                        if isinstance(item, dict)
                    ]
                    loaded_existing = True
            except (OSError, ValueError):
                self._entries = []

        if self._legacy_path and os.path.isfile(self._legacy_path):
            migrated_flag = os.path.join(app_data_dir(), ".legacy_history_migrated")
            if not os.path.exists(migrated_flag) or not loaded_existing:
                self._migrate_legacy_file(self._legacy_path, migrated_flag)

    def _migrate_legacy_file(self, legacy_path: str, flag_path: str) -> None:
        try:
            with open(legacy_path, "r", encoding="utf-8") as f:
                legacy_items = json.load(f)
        except (OSError, ValueError):
            return

        if not isinstance(legacy_items, list):
            return

        existing_urls = {e.source_url for e in self._entries if e.source_url}
        added = False
        for item in legacy_items:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url") or "").strip()
            if url and url in existing_urls:
                continue
            title = str(item.get("nombre") or "Elemento migrado")
            tipo = str(item.get("tipo") or "playlist")
            n_songs = item.get("n_canciones") or 0
            artist_label = (
                f"{tipo.capitalize()} ({n_songs})" if n_songs else tipo.capitalize()
            )
            fecha = str(
                item.get("fecha") or datetime.now().isoformat(timespec="seconds")
            )
            entry = DownloadHistoryEntry(
                entry_id=uuid.uuid4().hex,
                title=title,
                artist=artist_label,
                downloaded_at=fecha,
                audio_format="-",
                status="completed",
                source_url=url,
                file_path="",
                cover_url=str(item.get("portada") or ""),
                origin="migrated",
            )
            self._entries.append(entry)
            if url:
                existing_urls.add(url)
            added = True

        if added:
            self._save()

        try:
            with open(flag_path, "w", encoding="utf-8") as f:
                f.write(datetime.now().isoformat(timespec="seconds"))
        except OSError:
            pass

    def _save(self) -> None:
        parent = os.path.dirname(self._storage_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        try:
            with open(self._storage_path, "w", encoding="utf-8") as f:
                json.dump(
                    [asdict(e) for e in self._entries],
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
        except OSError as error:
            print(f"No se pudo guardar el historial de descargas: {error}")

    def record_download(
        self,
        title: str,
        artist: str,
        audio_format: str,
        status: str,
        source_url: str = "",
        file_path: str = "",
        cover_url: str = "",
        error_reason: str = "",
        ytmusic_id: str = "",
        origin: str = "url",
    ) -> DownloadHistoryEntry:
        entry = DownloadHistoryEntry(
            entry_id=uuid.uuid4().hex,
            title=title or "Sin título",
            artist=artist or "Desconocido",
            downloaded_at=datetime.now().isoformat(timespec="seconds"),
            audio_format=(audio_format or "mp3").upper(),
            status="completed" if status == "completed" else "failed",
            source_url=source_url or "",
            file_path=file_path or "",
            cover_url=cover_url or "",
            error_reason=error_reason or "",
            ytmusic_id=ytmusic_id or "",
            origin=origin,
        )
        self._entries.insert(0, entry)
        self._save()
        self.changed.emit()
        return entry

    def remove_entry(self, entry_id: str) -> None:
        """Elimina un registro del historial sin borrar el archivo del disco."""
        before = len(self._entries)
        self._entries = [e for e in self._entries if e.entry_id != entry_id]
        if len(self._entries) != before:
            self._save()
            self.changed.emit()

    def clear_all(self) -> None:
        if not self._entries:
            return
        self._entries = []
        self._save()
        self.changed.emit()

    def available_artists(self) -> List[str]:
        artists = sorted(
            {e.artist.strip() for e in self._entries if e.artist and e.artist.strip()},
            key=lambda s: s.casefold(),
        )
        return artists

    def query(
        self,
        search_text: str = "",
        date_filter: str = "all",
        artist_filter: str = "all",
        status_filter: str = "all",
        sort_by: str = "newest",
    ) -> List[DownloadHistoryEntry]:
        text = (search_text or "").strip().casefold()
        now = datetime.now()
        result: List[DownloadHistoryEntry] = []

        for entry in self._entries:
            if text:
                haystack = f"{entry.title} {entry.artist} {entry.audio_format}".casefold()
                if text not in haystack:
                    continue

            if artist_filter != "all" and entry.artist.strip() != artist_filter:
                continue

            eff_status = entry.effective_status
            if status_filter != "all" and eff_status != status_filter:
                continue

            if date_filter != "all":
                dt = self._parse_date(entry.downloaded_at)
                if dt is None:
                    continue
                if date_filter == "today" and dt.date() != now.date():
                    continue
                if date_filter == "7d" and (now - dt) > timedelta(days=7):
                    continue
                if date_filter == "30d" and (now - dt) > timedelta(days=30):
                    continue

            result.append(entry)

        if sort_by == "oldest":
            result.sort(key=lambda e: e.downloaded_at)
        elif sort_by == "title":
            result.sort(key=lambda e: e.title.casefold())
        else:
            result.sort(key=lambda e: e.downloaded_at, reverse=True)

        return result

    @staticmethod
    def _parse_date(raw: str) -> Optional[datetime]:
        try:
            return datetime.fromisoformat(raw)
        except ValueError:
            return None