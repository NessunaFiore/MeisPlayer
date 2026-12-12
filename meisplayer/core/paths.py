"""Rutas de datos por usuario (Windows). Todo queda en la máquina del usuario.

MEIS_DATA_DIR permite redirigir la carpeta (usado por las pruebas)."""

import os


def app_data_dir() -> str:
    override = os.environ.get("MEIS_DATA_DIR")
    if override:
        path = override
    else:
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        path = os.path.join(base, "MeisPlayer")
    os.makedirs(path, exist_ok=True)
    return path


def covers_dir() -> str:
    path = os.path.join(app_data_dir(), "covers")
    os.makedirs(path, exist_ok=True)
    return path


def library_db_path() -> str:
    return os.path.join(app_data_dir(), "library.db")


def lyrics_cache_dir() -> str:
    path = os.path.join(app_data_dir(), "lyrics_cache")
    os.makedirs(path, exist_ok=True)
    return path
