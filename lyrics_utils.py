#lyrics_utils.py

import os
import re
from dataclasses import dataclass


_TIMESTAMP_RE = re.compile(
    r"\[(\d+):([0-5]?\d)(?:[.:](\d{1,3}))?\]"
)
_OFFSET_RE = re.compile(r"(?im)^\[offset:([+-]?\d+)\]\s*$")


@dataclass(frozen=True)
class TimedLyric:
    timestamp_ms: int
    text: str


def parse_lrc(lyrics):
    offset_match = _OFFSET_RE.search(lyrics)
    offset_ms = int(offset_match.group(1)) if offset_match else 0
    timed_lyrics = []

    for line in lyrics.splitlines():
        matches = list(_TIMESTAMP_RE.finditer(line))
        if not matches:
            continue

        text = _TIMESTAMP_RE.sub("", line).strip()
        for match in matches:
            minutes = int(match.group(1))
            seconds = int(match.group(2))
            fraction = match.group(3) or "0"
            milliseconds = int(fraction.ljust(3, "0"))
            timestamp_ms = max(
                0,
                minutes * 60_000 + seconds * 1_000 + milliseconds + offset_ms,
            )
            timed_lyrics.append(TimedLyric(timestamp_ms, text))

    return sorted(timed_lyrics, key=lambda lyric: lyric.timestamp_ms)


def _format_lrc(timed_lyrics):
    lines = []
    for lyric in timed_lyrics:
        minutes, remainder_ms = divmod(lyric.timestamp_ms, 60_000)
        seconds, milliseconds = divmod(remainder_ms, 1_000)
        centiseconds = milliseconds // 10
        lines.append(
            f"[{minutes:02d}:{seconds:02d}.{centiseconds:02d}]{lyric.text}"
        )
    return "\n".join(lines) + "\n"


def _plain_lyrics(lyrics):
    lines = []
    for line in lyrics.splitlines():
        text = _TIMESTAMP_RE.sub("", line).strip()
        if text:
            lines.append(text)
    return "\n".join(lines)


def guardar_letra(ruta_audio, formato, lyrics):
    formato = formato.lower()
    if formato not in ("mp3", "m4a"):
        raise ValueError("El formato de descarga seleccionado no está disponible.")

    if not isinstance(lyrics, str) or not lyrics.strip():
        return False

    timed_lyrics = parse_lrc(lyrics)
    if timed_lyrics:
        ruta_lrc = os.path.splitext(ruta_audio)[0] + ".lrc"
        with open(ruta_lrc, "w", encoding="utf-8", newline="\n") as lrc_file:
            lrc_file.write(_format_lrc(timed_lyrics))

    plain_lyrics = _plain_lyrics(lyrics)

    if formato == "mp3":
        from mutagen.id3 import ID3, SYLT, USLT
        from mutagen.mp3 import MP3

        audio = MP3(ruta_audio, ID3=ID3)
        if audio.tags is None:
            audio.add_tags()
        audio.tags.delall("USLT")
        audio.tags.delall("SYLT")
        audio.tags.add(USLT(encoding=1, lang="eng", desc="", text=plain_lyrics))
        if timed_lyrics:
            audio.tags.add(SYLT(
                encoding=1,
                lang="eng",
                format=2,
                type=1,
                desc="",
                text=[(lyric.text, lyric.timestamp_ms) for lyric in timed_lyrics],
            ))
        audio.save(v2_version=3)
    elif formato == "m4a":
        from mutagen.mp4 import MP4

        audio = MP4(ruta_audio)
        audio["©lyr"] = [plain_lyrics]
        audio.save()
    return bool(timed_lyrics)


def buscar_y_guardar_letra(ruta_audio, formato, artista, titulo):
    import syncedlyrics

    lyrics = syncedlyrics.search(f"{artista} - {titulo}")
    if not lyrics:
        return False
    return guardar_letra(ruta_audio, formato, lyrics)
