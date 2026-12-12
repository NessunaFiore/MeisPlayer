"""Descubrimiento de letras (F6 / H9) por orden de prioridad:
1. .lrc junto al archivo de audio
2. Etiquetas incrustadas (ID3 SYLT/USLT, Vorbis LYRICS, MP4 ©lyr)
3. Carpeta opcional de letras configurada por el usuario
4. Búsqueda online opt-in (LRCLIB, desactivada por defecto) con caché local
5. .txt junto al archivo de audio / carga manual
"""

import hashlib
import os
import re
import shutil
from dataclasses import dataclass
from typing import Optional

from meisplayer.core.paths import lyrics_cache_dir
from meisplayer.lyrics.lrc import LrcDocument, LrcLine, decode_lrc_bytes, parse_lrc, parse_lrc_bytes, set_offset_tag


@dataclass
class LyricsResult:
    doc: LrcDocument
    source: str  # "sidecar" | "embedded" | "folder" | "lrclib" | "cache" | "txt" | "manual"
    lrc_path: Optional[str] = None


def _safe_read_lrc(path: str, source: str) -> Optional[LyricsResult]:
    if not path or not os.path.isfile(path):
        return None
    try:
        with open(path, "rb") as f:
            doc = parse_lrc_bytes(f.read())
        if doc.is_synced or doc.unsynced:
            return LyricsResult(doc=doc, source=source, lrc_path=path if path.lower().endswith(".lrc") else None)
    except OSError:
        return None
    return None


def read_embedded_lyrics(audio_path: str) -> Optional[LrcDocument]:
    """Lee letras incrustadas (SYLT/USLT, Vorbis LYRICS, MP4 ©lyr) en solo lectura."""
    try:
        import mutagen

        audio = mutagen.File(audio_path)
        if audio is None or audio.tags is None:
            return None
        tags = audio.tags
        if hasattr(tags, "getall"):
            sylts = tags.getall("SYLT")
            if sylts:
                lines = [
                    LrcLine(time_ms=int(ms), text=str(txt).strip())
                    for txt, ms in sylts[0].text
                ]
                lines.sort(key=lambda l: l.time_ms)
                return LrcDocument(lines=lines)
            uslts = tags.getall("USLT")
            if uslts and getattr(uslts[0], "text", ""):
                return parse_lrc(str(uslts[0].text))
        if "\xa9lyr" in tags and tags["\xa9lyr"]:
            return parse_lrc(str(tags["\xa9lyr"][0]))
        for key in ("syncedlyrics", "lyrics", "unsyncedlyrics"):
            if key in tags and tags[key]:
                val = tags[key]
                return parse_lrc(str(val[0] if isinstance(val, list) else val))
    except Exception:
        return None
    return None


def _sanitize_name(text: str) -> str:
    return re.sub(r'[<>:"/\\|?*]+', "_", (text or "").strip())


def discover_local_lyrics(
    audio_path: str,
    artist: str = "",
    title: str = "",
    extra_folder: str = "",
) -> Optional[LyricsResult]:
    """Busca letra local siguiendo el orden de prioridad definido en F6."""
    if not audio_path:
        return None
    base = os.path.splitext(audio_path)[0]

    # 1. Archivo .lrc junto al audio
    for ext in (".lrc", ".LRC"):
        res = _safe_read_lrc(base + ext, "sidecar")
        if res is not None:
            return res

    # 2. Etiquetas incrustadas
    embedded = read_embedded_lyrics(audio_path)
    if embedded and (embedded.is_synced or embedded.unsynced):
        return LyricsResult(doc=embedded, source="embedded")

    # 3. Carpeta opcional de letras
    if extra_folder and os.path.isdir(extra_folder):
        audio_stem = os.path.splitext(os.path.basename(audio_path))[0]
        candidates = [audio_stem]
        if artist and title:
            candidates.append(f"{_sanitize_name(artist)} - {_sanitize_name(title)}")
        if title:
            candidates.append(_sanitize_name(title))
        for cand in candidates:
            for ext in (".lrc", ".txt"):
                res = _safe_read_lrc(os.path.join(extra_folder, cand + ext), "folder")
                if res is not None:
                    return res

    # 4. Archivo .txt junto al audio (letra plana)
    res = _safe_read_lrc(base + ".txt", "txt")
    if res is not None:
        return res
    return None


def _cache_key(artist: str, title: str, duration_s: float) -> str:
    raw = f"{(artist or '').strip().casefold()}|{(title or '').strip().casefold()}|{int(round(duration_s or 0))}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:20]


def fetch_lrclib_lyrics(
    artist: str,
    title: str,
    duration_s: float = 0.0,
    cache_dir: Optional[str] = None,
    timeout: float = 6.0,
) -> Optional[LyricsResult]:
    """Consulta LRCLIB (solo si el usuario activó el opt-in) y cachea localmente."""
    if not title or not title.strip():
        return None
    cdir = cache_dir or lyrics_cache_dir()
    os.makedirs(cdir, exist_ok=True)
    key = _cache_key(artist, title, duration_s)
    cached_lrc = os.path.join(cdir, f"{key}.lrc")
    res = _safe_read_lrc(cached_lrc, "cache")
    if res is not None:
        return res

    try:
        import requests

        params = {"track_name": title.strip()}
        if artist and artist.strip():
            params["artist_name"] = artist.strip()
        if duration_s and duration_s > 0:
            params["duration"] = int(round(duration_s))
        headers = {"User-Agent": "MeisPlayer/1.0 (https://github.com/NessunaFiore/MeisPlayer)"}
        resp = requests.get("https://lrclib.net/api/get", params=params, headers=headers, timeout=timeout)
        if resp.status_code == 404:
            # Fallback a /api/search
            resp = requests.get("https://lrclib.net/api/search", params=params, headers=headers, timeout=timeout)
            if resp.status_code != 200:
                return None
            items = resp.json()
            data = items[0] if isinstance(items, list) and items else None
        elif resp.status_code == 200:
            data = resp.json()
        else:
            return None

        if not isinstance(data, dict):
            return None
        text = data.get("syncedLyrics") or data.get("plainLyrics") or ""
        if not isinstance(text, str) or not text.strip():
            return None
        with open(cached_lrc, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        doc = parse_lrc(text)
        if doc.is_synced or doc.unsynced:
            return LyricsResult(doc=doc, source="lrclib", lrc_path=cached_lrc)
    except Exception:
        return None
    return None


def save_lrc_offset(lrc_path: str, total_offset_ms: int) -> str:
    """Guarda [offset:] en el archivo .lrc creando copia .bak si no existe aún."""
    if not lrc_path or not os.path.isfile(lrc_path):
        raise FileNotFoundError(lrc_path)
    bak_path = lrc_path + ".bak"
    if not os.path.exists(bak_path):
        shutil.copy2(lrc_path, bak_path)
    with open(lrc_path, "rb") as f:
        raw = decode_lrc_bytes(f.read())
    updated = set_offset_tag(raw, int(total_offset_ms))
    with open(lrc_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(updated)
    return bak_path
