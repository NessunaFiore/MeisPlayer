"""Lectura de etiquetas y modelo de pista (local y streaming). NUNCA escribe en los archivos."""

import hashlib
import os
from dataclasses import dataclass
from typing import Optional

COVER_FILE_NAMES = ("cover", "folder", "front", "album", "albumart")
COVER_FILE_EXTS = (".jpg", ".jpeg", ".png")


@dataclass
class TrackInfo:
    path: str
    title: str
    artist: str = ""
    album: str = ""
    duration_s: float = 0.0
    cover: Optional[bytes] = None  # bytes de imagen embebida (solo cuando se pide)
    album_artist: str = ""
    track_no: int = 0
    mtime: float = 0.0
    cover_key: str = ""
    source_type: str = "local"  # "local" | "streaming"
    ytmusic_id: str = ""
    cover_url: str = ""
    stream_url: str = ""

    @property
    def display_artist(self) -> str:
        return self.artist or self.album_artist

    @property
    def is_streaming(self) -> bool:
        return self.source_type == "streaming"

    @property
    def is_local(self) -> bool:
        return self.source_type != "streaming"

    @property
    def track_id(self) -> str:
        """Identificador estable para playlists y favoritos (local o streaming)."""
        if self.is_streaming and self.ytmusic_id:
            return f"ytmusic:{self.ytmusic_id}"
        if self.path:
            return os.path.normpath(self.path)
        if self.ytmusic_id:
            return f"ytmusic:{self.ytmusic_id}"
        return f"meta:{self.title.casefold()}|{self.artist.casefold()}"

    @property
    def share_url(self) -> str:
        if self.ytmusic_id:
            return f"https://music.youtube.com/watch?v={self.ytmusic_id}"
        return ""

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "title": self.title,
            "artist": self.artist,
            "album": self.album,
            "duration_s": float(self.duration_s or 0.0),
            "album_artist": self.album_artist,
            "track_no": int(self.track_no or 0),
            "mtime": float(self.mtime or 0.0),
            "cover_key": self.cover_key,
            "source_type": self.source_type,
            "ytmusic_id": self.ytmusic_id,
            "cover_url": self.cover_url,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TrackInfo":
        source_type = str(data.get("source_type") or "local")
        if source_type not in ("local", "streaming"):
            source_type = "local"
        return cls(
            path=str(data.get("path") or ""),
            title=str(data.get("title") or "Sin título"),
            artist=str(data.get("artist") or ""),
            album=str(data.get("album") or ""),
            duration_s=float(data.get("duration_s") or 0.0),
            album_artist=str(data.get("album_artist") or ""),
            track_no=int(data.get("track_no") or 0),
            mtime=float(data.get("mtime") or 0.0),
            cover_key=str(data.get("cover_key") or ""),
            source_type=source_type,
            ytmusic_id=str(data.get("ytmusic_id") or ""),
            cover_url=str(data.get("cover_url") or ""),
        )


def make_cover_key(album: str, artist: str) -> str:
    """Clave estable de carátula por (álbum, artista)."""
    raw = f"{(album or '').strip().casefold()}|{(artist or '').strip().casefold()}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def _first(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        value = value[0] if value else ""
    return str(value).strip()


def _track_no(value) -> int:
    text = _first(value)
    try:
        return int(text.split("/")[0])
    except (ValueError, IndexError):
        return 0


def _cover_from(audio) -> Optional[bytes]:
    tags = getattr(audio, "tags", None)
    try:
        # FLAC: lista de pictures
        pics = getattr(audio, "pictures", None)
        if pics:
            return bytes(pics[0].data)
        if tags is None:
            return None
        # ID3 (MP3, WAV)
        if hasattr(tags, "getall"):
            apics = tags.getall("APIC")
            if apics:
                return bytes(apics[0].data)
        # MP4
        if "covr" in tags:
            return bytes(tags["covr"][0])
        # Vorbis (ogg/opus) con METADATA_BLOCK_PICTURE base64
        if "metadata_block_picture" in tags:
            import base64
            from mutagen.flac import Picture

            return bytes(Picture(base64.b64decode(tags["metadata_block_picture"][0])).data)
    except Exception:
        return None
    return None


def folder_cover(path: str) -> Optional[bytes]:
    """Imagen suelta junto al audio (cover.jpg, folder.png...). Solo lectura."""
    try:
        folder = os.path.dirname(path)
        names = {n.lower(): n for n in os.listdir(folder)}
        for base in COVER_FILE_NAMES:
            for ext in COVER_FILE_EXTS:
                real = names.get(base + ext)
                if real:
                    with open(os.path.join(folder, real), "rb") as f:
                        return f.read()
    except OSError:
        return None
    return None


def read_track(path: str, with_cover: bool = False) -> TrackInfo:
    """Lee metadatos; si falla devuelve título = nombre de archivo. Nunca lanza."""
    fallback = TrackInfo(path=path, title=os.path.splitext(os.path.basename(path))[0])
    try:
        fallback.mtime = os.path.getmtime(path)
    except OSError:
        pass
    try:
        import mutagen

        audio = mutagen.File(path)  # abre en solo lectura
        if audio is None:
            fallback.cover_key = make_cover_key("", "")
            return fallback
        info = TrackInfo(path=path, title=fallback.title, mtime=fallback.mtime)
        tags = audio.tags
        if tags is not None and hasattr(tags, "getall"):  # ID3 (MP3, WAV, AIFF)
            def frame(fid):
                fr = tags.getall(fid)
                return _first(fr[0].text) if fr and hasattr(fr[0], "text") else ""

            info.title = frame("TIT2") or fallback.title
            info.artist = frame("TPE1")
            info.album = frame("TALB")
            info.album_artist = frame("TPE2")
            info.track_no = _track_no(frame("TRCK"))
        elif tags is not None and "\xa9nam" in tags:  # MP4/M4A
            info.title = _first(tags.get("\xa9nam")) or fallback.title
            info.artist = _first(tags.get("\xa9ART"))
            info.album = _first(tags.get("\xa9alb"))
            info.album_artist = _first(tags.get("aART"))
            try:
                info.track_no = int(tags["trkn"][0][0])
            except Exception:
                info.track_no = 0
        elif tags is not None:  # Vorbis comments (FLAC, OGG, Opus)
            def vc(key):
                try:
                    return _first(tags.get(key))
                except Exception:
                    return ""

            info.title = vc("title") or fallback.title
            info.artist = vc("artist")
            info.album = vc("album")
            info.album_artist = vc("albumartist")
            info.track_no = _track_no(vc("tracknumber"))
        if getattr(audio, "info", None) is not None:
            info.duration_s = float(getattr(audio.info, "length", 0.0) or 0.0)
        info.cover_key = make_cover_key(info.album, info.album_artist or info.artist)
        if with_cover:
            info.cover = _cover_from(audio) or folder_cover(path)
        return info
    except Exception:
        return fallback


def read_cover(path: str) -> Optional[bytes]:
    """Carátula embebida (o imagen de carpeta) de un archivo. Nunca lanza."""
    try:
        import mutagen

        audio = mutagen.File(path)
        data = _cover_from(audio) if audio is not None else None
        return data or folder_cover(path)
    except Exception:
        return None