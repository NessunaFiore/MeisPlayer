"""Rutas de datos por usuario (Windows). Todo queda en la máquina del usuario."""

import os


def app_data_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "MeisPlayer")
    os.makedirs(path, exist_ok=True)
    return path
