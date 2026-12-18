"""Capa de servicios POO para Playlists y Favoritos con persistencia local."""

from dataclasses import dataclass, field
from datetime import datetime
import json
import os
import urllib.request
import uuid
from typing import List, Optional, Union

from PIL import Image
from PySide6.QtCore import QObject, Signal

from meisplayer.core.paths import app_data_dir
from meisplayer.library.tags import TrackInfo, read_track

FAVORITES_PLAYLIST_ID = "system_favorites"
FAVORITES_PLAYLIST_NAME = "Favoritos"


def playlist_covers_dir() -> str:
    path = os.path.join(app_data_dir(), "playlist_covers")
    os.makedirs(path, exist_ok=True)
    return path


@dataclass
class Playlist:
    """Representa una playlist de usuario o la playlist del sistema 'Favoritos'."""

    playlist_id: str
    name: str
    cover_path: str = ""
    is_system: bool = False
    system_kind: str = ""  # "favorites" | ""
    tracks: List[TrackInfo] = field(default_factory=list)
    created_at: str = ""
    ytmusic_playlist_id: str = ""

    @property
    def is_favorites(self) -> bool:
        return self.playlist_id == FAVORITES_PLAYLIST_ID or self.system_kind == "favorites"

    @property
    def track_count(self) -> int:
        return len(self.tracks)

    def to_dict(self) -> dict:
        return {
            "playlist_id": self.playlist_id,
            "name": self.name,
            "cover_path": self.cover_path,
            "is_system": self.is_system,
            "system_kind": self.system_kind,
            "created_at": self.created_at,
            "ytmusic_playlist_id": self.ytmusic_playlist_id,
            "tracks": [trk.to_dict() for trk in self.tracks],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Playlist":
        raw_tracks = data.get("tracks") or []
        tracks = [
            TrackInfo.from_dict(item)
            for item in raw_tracks
            if isinstance(item, dict)
        ]
        return cls(
            playlist_id=str(data.get("playlist_id") or uuid.uuid4().hex),
            name=str(data.get("name") or "Sin nombre"),
            cover_path=str(data.get("cover_path") or ""),
            is_system=bool(data.get("is_system", False)),
            system_kind=str(data.get("system_kind") or ""),
            tracks=tracks,
            created_at=str(
                data.get("created_at") or datetime.now().isoformat(timespec="seconds")
            ),
            ytmusic_playlist_id=str(data.get("ytmusic_playlist_id") or ""),
        )


class PlaylistService(QObject):
    """
    Servicio central de gestión de playlists locales y de streaming.

    - Garantiza que 'Favoritos' siempre exista, aparezca primera y no se pueda
      renombrar ni eliminar.
    - Guarda portadas recortadas en formato cuadrado (512x512) en disco local.
    - Migra automáticamente playlists provisionales del Hito 5 y legadas de SQLite.
    """

    changed = Signal()

    COVER_SIZE = 512

    def __init__(
        self,
        store=None,
        storage_path: Optional[str] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._store = store
        self._storage_path = storage_path or os.path.join(
            app_data_dir(), "playlists.json"
        )
        self._playlists: List[Playlist] = []
        self._load()
        self._ensure_favorites()
        self._migrate_legacy_sqlite_playlists()
        self._migrate_hito5_provisional_playlists()

    # --- consultas ---
    def listar(self) -> List[Playlist]:
        """Devuelve todas las playlists, siempre con 'Favoritos' primero."""
        self._ensure_favorites()
        favs = [p for p in self._playlists if p.is_favorites]
        others = [p for p in self._playlists if not p.is_favorites]
        return favs + others

    def listar_usuario(self) -> List[Playlist]:
        """Devuelve únicamente las playlists creadas/importadas por el usuario."""
        return [p for p in self.listar() if not p.is_favorites]

    def obtener(self, playlist_id: str) -> Optional[Playlist]:
        for pl in self._playlists:
            if pl.playlist_id == playlist_id:
                return pl
        return None

    def contiene(self, playlist_id: str, track_or_id: Union[TrackInfo, str]) -> bool:
        pl = self.obtener(playlist_id)
        if pl is None:
            return False
        target_id = self._extract_track_id(track_or_id)
        return any(trk.track_id == target_id for trk in pl.tracks)

    # --- mutaciones ---
    def crear(self, name: str, cover_image_path: Optional[str] = None) -> Playlist:
        clean_name = (name or "").strip()
        if not clean_name:
            raise ValueError("El nombre de la playlist no puede estar vacío.")
        if clean_name.casefold() == FAVORITES_PLAYLIST_NAME.casefold():
            raise ValueError("El nombre 'Favoritos' está reservado para el sistema.")

        pl = Playlist(
            playlist_id=uuid.uuid4().hex,
            name=clean_name,
            created_at=datetime.now().isoformat(timespec="seconds"),
        )
        if cover_image_path:
            pl.cover_path = self._save_square_cover(pl.playlist_id, cover_image_path)

        self._playlists.append(pl)
        self._save()
        self.changed.emit()
        return pl

    def renombrar(self, playlist_id: str, new_name: str) -> Playlist:
        pl = self._require_playlist(playlist_id)
        if pl.is_favorites:
            raise ValueError("La playlist 'Favoritos' no se puede renombrar.")
        clean_name = (new_name or "").strip()
        if not clean_name:
            raise ValueError("El nombre de la playlist no puede estar vacío.")
        if clean_name.casefold() == FAVORITES_PLAYLIST_NAME.casefold():
            raise ValueError("El nombre 'Favoritos' está reservado para el sistema.")

        pl.name = clean_name
        self._save()
        self.changed.emit()
        return pl

    def actualizar_portada(self, playlist_id: str, image_path: str) -> Playlist:
        pl = self._require_playlist(playlist_id)
        if not image_path or not os.path.isfile(image_path):
            raise FileNotFoundError("La imagen seleccionada no existe.")
        pl.cover_path = self._save_square_cover(pl.playlist_id, image_path)
        self._save()
        self.changed.emit()
        return pl

    def quitar_portada(self, playlist_id: str) -> Playlist:
        pl = self._require_playlist(playlist_id)
        if pl.cover_path and os.path.isfile(pl.cover_path):
            try:
                os.remove(pl.cover_path)
            except OSError:
                pass
        pl.cover_path = ""
        self._save()
        self.changed.emit()
        return pl

    def eliminar(self, playlist_id: str) -> None:
        pl = self._require_playlist(playlist_id)
        if pl.is_favorites or pl.is_system:
            raise ValueError("La playlist 'Favoritos' no se puede eliminar.")
        if pl.cover_path and os.path.isfile(pl.cover_path):
            try:
                os.remove(pl.cover_path)
            except OSError:
                pass
        self._playlists = [p for p in self._playlists if p.playlist_id != playlist_id]
        self._save()
        self.changed.emit()

    def agregar(self, playlist_id: str, track: TrackInfo) -> bool:
        """Agrega una canción (local o streaming). Devuelve False si ya existía."""
        pl = self._require_playlist(playlist_id)
        if self.contiene(playlist_id, track):
            return False
        pl.tracks.append(TrackInfo.from_dict(track.to_dict()))
        self._save()
        self.changed.emit()
        return True

    def quitar(self, playlist_id: str, track_or_id: Union[TrackInfo, str]) -> bool:
        """Quita una canción de la playlist sin borrar archivos del disco."""
        pl = self._require_playlist(playlist_id)
        target_id = self._extract_track_id(track_or_id)
        before = len(pl.tracks)
        pl.tracks = [trk for trk in pl.tracks if trk.track_id != target_id]
        if len(pl.tracks) != before:
            self._save()
            self.changed.emit()
            return True
        return False

    def reordenar(self, playlist_id: str, from_index: int, to_index: int) -> bool:
        """Mueve una canción de from_index a to_index dentro de la playlist."""
        pl = self._require_playlist(playlist_id)
        n = len(pl.tracks)
        if not (0 <= from_index < n) or not (0 <= to_index < n) or from_index == to_index:
            return False
        track = pl.tracks.pop(from_index)
        pl.tracks.insert(to_index, track)
        self._save()
        self.changed.emit()
        return True

    def importar_desde_provisional(self) -> int:
        """Permite re-ejecutar la migración si el usuario importa nuevas playlists en Hito 5."""
        return self._migrate_hito5_provisional_playlists()

    # --- helpers internos ---
    def _require_playlist(self, playlist_id: str) -> Playlist:
        pl = self.obtener(playlist_id)
        if pl is None:
            raise KeyError(f"Playlist no encontrada: {playlist_id}")
        return pl

    @staticmethod
    def _extract_track_id(track_or_id: Union[TrackInfo, str]) -> str:
        if isinstance(track_or_id, TrackInfo):
            return track_or_id.track_id
        raw = str(track_or_id or "").strip()
        if raw.startswith("ytmusic:"):
            return raw
        return os.path.normpath(raw) if raw else ""

    def _ensure_favorites(self) -> None:
        fav = self.obtener(FAVORITES_PLAYLIST_ID)
        if fav is None:
            fav = Playlist(
                playlist_id=FAVORITES_PLAYLIST_ID,
                name=FAVORITES_PLAYLIST_NAME,
                is_system=True,
                system_kind="favorites",
                created_at=datetime.now().isoformat(timespec="seconds"),
            )
            self._playlists.insert(0, fav)
            self._save()
        else:
            fav.name = FAVORITES_PLAYLIST_NAME
            fav.is_system = True
            fav.system_kind = "favorites"

    def _save_square_cover(self, playlist_id: str, source_image_path: str) -> str:
        dest_path = os.path.join(playlist_covers_dir(), f"{playlist_id}.jpg")
        with Image.open(source_image_path) as img:
            rgb = img.convert("RGB")
            w, h = rgb.size
            side = min(w, h)
            left = (w - side) // 2
            top = (h - side) // 2
            cropped = rgb.crop((left, top, left + side, top + side))
            resized = cropped.resize(
                (self.COVER_SIZE, self.COVER_SIZE),
                Image.Resampling.LANCZOS,
            )
            resized.save(dest_path, format="JPEG", quality=92, subsampling=0)
        return dest_path

    def _download_cover_if_possible(self, playlist_id: str, url: str) -> str:
        if not url:
            return ""
        dest_path = os.path.join(playlist_covers_dir(), f"{playlist_id}.jpg")
        tmp_path = dest_path + ".tmp"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as resp, open(tmp_path, "wb") as f:
                f.write(resp.read())
            saved = self._save_square_cover(playlist_id, tmp_path)
            return saved
        except Exception:
            return ""
        finally:
            if os.path.isfile(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    def _load(self) -> None:
        self._playlists = []
        if not os.path.isfile(self._storage_path):
            return
        try:
            with open(self._storage_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                self._playlists = [
                    Playlist.from_dict(item)
                    for item in data
                    if isinstance(item, dict)
                ]
        except (OSError, ValueError):
            self._playlists = []

    def _save(self) -> None:
        parent = os.path.dirname(self._storage_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        tmp_path = self._storage_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(
                [p.to_dict() for p in self._playlists],
                f,
                ensure_ascii=False,
                indent=2,
            )
        os.replace(tmp_path, self._storage_path)

    def _migrate_legacy_sqlite_playlists(self) -> None:
        if self._store is None:
            return
        flag_key = "playlists_sqlite_migrated_v6"
        if self._store.get(flag_key, False):
            return
        try:
            legacy_rows = self._store.playlists()
        except Exception:
            return

        existing_names = {p.name.casefold() for p in self._playlists}
        changed = False
        for pid, name, _count in legacy_rows:
            clean = (name or "").strip()
            if not clean or clean.casefold() in existing_names:
                continue
            paths = self._store.playlist_paths(pid)
            tracks = [read_track(p) for p in paths if os.path.isfile(p)]
            pl = Playlist(
                playlist_id=uuid.uuid4().hex,
                name=clean,
                tracks=tracks,
                created_at=datetime.now().isoformat(timespec="seconds"),
            )
            self._playlists.append(pl)
            existing_names.add(clean.casefold())
            changed = True

        if changed:
            self._save()
        self._store.set(flag_key, True)

    def _migrate_hito5_provisional_playlists(self) -> int:
        provisional_path = os.path.join(
            app_data_dir(), "imported_ytmusic_playlists.json"
        )
        if not os.path.isfile(provisional_path):
            return 0
        try:
            with open(provisional_path, "r", encoding="utf-8") as f:
                provisional = json.load(f)
        except (OSError, ValueError):
            return 0

        if not isinstance(provisional, list) or not provisional:
            return 0

        existing_yt_ids = {
            p.ytmusic_playlist_id for p in self._playlists if p.ytmusic_playlist_id
        }
        migrated_count = 0

        for item in provisional:
            if not isinstance(item, dict):
                continue
            yt_pl_id = str(item.get("ytmusic_playlist_id") or "")
            if yt_pl_id and yt_pl_id in existing_yt_ids:
                continue

            pl_id = str(item.get("id") or uuid.uuid4().hex)
            name = str(item.get("name") or "Playlist de YouTube Music").strip()
            if name.casefold() == FAVORITES_PLAYLIST_NAME.casefold():
                name = f"{name} (YT Music)"

            tracks: List[TrackInfo] = []
            for raw_t in item.get("tracks") or []:
                if not isinstance(raw_t, dict):
                    continue
                vid = str(raw_t.get("ytmusic_id") or "")
                tracks.append(
                    TrackInfo(
                        path=str(raw_t.get("url") or f"https://music.youtube.com/watch?v={vid}"),
                        title=str(raw_t.get("title") or "Sin título"),
                        artist=str(raw_t.get("artist") or "Desconocido"),
                        album=str(raw_t.get("album") or ""),
                        duration_s=float(raw_t.get("duration_s") or 0.0),
                        source_type="streaming",
                        ytmusic_id=vid,
                        cover_url=str(raw_t.get("cover_url") or ""),
                    )
                )

            cover_path = self._download_cover_if_possible(
                pl_id, str(item.get("cover_url") or "")
            )
            pl = Playlist(
                playlist_id=pl_id,
                name=name,
                cover_path=cover_path,
                tracks=tracks,
                created_at=str(
                    item.get("imported_at")
                    or datetime.now().isoformat(timespec="seconds")
                ),
                ytmusic_playlist_id=yt_pl_id,
            )
            self._playlists.append(pl)
            if yt_pl_id:
                existing_yt_ids.add(yt_pl_id)
            migrated_count += 1

        if migrated_count:
            self._save()
            self.changed.emit()

        # Renombra el archivo provisional para marcar que ya fue migrado sin perder respaldo.
        backup_path = provisional_path + ".migrated"
        try:
            if os.path.isfile(backup_path):
                os.remove(backup_path)
            os.replace(provisional_path, backup_path)
        except OSError:
            pass

        return migrated_count


class FavoritesService(QObject):
    """Capa de servicio dedicada para la playlist especial del sistema 'Favoritos'."""

    changed = Signal()

    def __init__(
        self,
        playlist_service: PlaylistService,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._playlists = playlist_service
        self._playlists.changed.connect(self.changed.emit)

    def playlist(self) -> Playlist:
        pl = self._playlists.obtener(FAVORITES_PLAYLIST_ID)
        assert pl is not None
        return pl

    def listar(self) -> List[TrackInfo]:
        return list(self.playlist().tracks)

    def contiene(self, track_or_id: Union[TrackInfo, str]) -> bool:
        return self._playlists.contiene(FAVORITES_PLAYLIST_ID, track_or_id)

    def agregar(self, track: TrackInfo) -> bool:
        return self._playlists.agregar(FAVORITES_PLAYLIST_ID, track)

    def quitar(self, track_or_id: Union[TrackInfo, str]) -> bool:
        return self._playlists.quitar(FAVORITES_PLAYLIST_ID, track_or_id)

    def alternar(self, track: TrackInfo) -> bool:
        """Agrega si no está, quita si ya está. Devuelve True si quedó en Favoritos."""
        if self.contiene(track):
            self.quitar(track)
            return False
        self.agregar(track)
        return True