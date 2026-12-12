"""Indexado de carpetas de audio (solo lectura)."""

import os
from typing import Callable, Iterator, Optional

AUDIO_EXTENSIONS = (".mp3", ".flac", ".wav", ".ogg", ".oga", ".m4a", ".mp4", ".opus")


def is_audio_file(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in AUDIO_EXTENSIONS


def scan_folder(
    folder: str, should_cancel: Optional[Callable[[], bool]] = None
) -> Iterator[str]:
    """Rinde rutas de audio de forma recursiva y ordenada. Ignora errores de acceso."""
    stack = [folder]
    while stack:
        current = stack.pop()
        if should_cancel and should_cancel():
            return
        try:
            with os.scandir(current) as it:
                entries = sorted(it, key=lambda e: e.name.lower())
        except OSError:
            continue
        subdirs = []
        for entry in entries:
            try:
                if entry.is_dir(follow_symlinks=False):
                    subdirs.append(entry.path)
                elif entry.is_file() and is_audio_file(entry.name):
                    yield entry.path
            except OSError:
                continue
        stack.extend(reversed(subdirs))
