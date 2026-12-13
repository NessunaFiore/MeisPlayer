import json
import os
import sys

from .idiomas import IDIOMAS

IDIOMA_POR_DEFECTO = "esp"
IDIOMAS_DISPONIBLES = tuple(IDIOMAS.keys())

_idioma_actual = None


def _ruta_config():
    """Devuelve la ruta de config.json (misma lógica que Downloader)."""
    if getattr(sys, "frozen", False):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, "config.json")


def _leer_config():
    ruta = _ruta_config()
    if not os.path.exists(ruta):
        return {}
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _escribir_config(data):
    ruta = _ruta_config()
    try:
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        return True
    except OSError as error:
        print(f"No se pudo guardar el idioma: {error}")
        return False


def obtener_idioma():
    """Devuelve el código de idioma activo (cargándolo si hace falta)."""
    global _idioma_actual
    if _idioma_actual is not None:
        return _idioma_actual

    config = _leer_config()
    idioma = config.get("IDIOMA")
    if idioma not in IDIOMAS:
        idioma = IDIOMA_POR_DEFECTO
    _idioma_actual = idioma
    return idioma


def guardar_idioma(codigo):
    """Persiste el idioma en config.json y lo activa en memoria."""
    global _idioma_actual
    if codigo not in IDIOMAS:
        raise ValueError(f"Idioma no válido: {codigo}")
    config = _leer_config()
    config["IDIOMA"] = codigo
    if not _escribir_config(config):
        raise OSError("No se pudo escribir config.json")
    _idioma_actual = codigo
    return codigo


def idioma_esta_configurado():
    """True si el usuario ya eligió idioma alguna vez."""
    return _leer_config().get("IDIOMA") in IDIOMAS


def tr(clave, **kwargs):
    """
    Traduce una clave al idioma activo.
    Soporta .format(**kwargs). Si la clave no existe, devuelve la clave.
    """
    textos = IDIOMAS.get(obtener_idioma(), IDIOMAS[IDIOMA_POR_DEFECTO])
    texto = textos.get(clave, IDIOMAS[IDIOMA_POR_DEFECTO].get(clave, clave))
    if kwargs:
        try:
            return texto.format(**kwargs)
        except (KeyError, IndexError):
            return texto
    return texto