"""Lectura de etiquetas y carátula con mutagen. NUNCA escribe en los archivos."""

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class TrackInfo:
    path: str
    title: str
    artist: str = ""
    album: str = ""
    duration_s: float = 0.0
    cover: Optional[bytes] = None  # bytes de imagen embebida (solo cuando se pide)


def _first(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        value = value[0] if value else ""
    return str(value).strip()


def _cover_from(audio) -> Optional[bytes]:
    tags = getattr(audio, "tags", None)
    try:
        # FLAC / Opus-Ogg: lista de pictures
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


def read_track(path: str, with_cover: bool = False) -> TrackInfo:
    """Lee metadatos; si falla devuelve título = nombre de archivo. Nunca lanza."""
    fallback = TrackInfo(path=path, title=os.path.splitext(os.path.basename(path))[0])
    try:
        import mutagen

        audio = mutagen.File(path)  # abre en solo lectura
        if audio is None:
            return fallback
        info = TrackInfo(path=path, title=fallback.title)
        tags = audio.tags
        if tags is not None and hasattr(tags, "getall"):  # ID3 (MP3, WAV, AIFF)
            def frame(fid):
                fr = tags.getall(fid)
                return _first(fr[0].text) if fr and hasattr(fr[0], "text") else ""

            info.title = frame("TIT2") or fallback.title
            info.artist = frame("TPE1")
            info.album = frame("TALB")
        elif tags is not None and "\xa9nam" in tags:  # MP4/M4A
            info.title = _first(tags.get("\xa9nam")) or fallback.title
            info.artist = _first(tags.get("\xa9ART"))
            info.album = _first(tags.get("\xa9alb"))
        elif tags is not None:  # Vorbis comments (FLAC, OGG, Opus)
            def vc(key):
                try:
                    return _first(tags.get(key))
                except Exception:
                    return ""

            info.title = vc("title") or fallback.title
            info.artist = vc("artist")
            info.album = vc("album")
        if getattr(audio, "info", None) is not None:
            info.duration_s = float(getattr(audio.info, "length", 0.0) or 0.0)
        if with_cover:
            info.cover = _cover_from(audio)
        return info
    except Exception:
        return fallback
