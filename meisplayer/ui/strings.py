"""Textos del reproductor (es/en; otros idiomas caen a inglés)."""

_STRINGS = {
    "esp": {
        "nav": "Reproductor", "add_folder": "Añadir carpeta", "add_files": "Añadir archivos",
        "clear": "Vaciar", "empty": "Añade una carpeta o arrastra archivos de audio aquí.",
        "scanning": "Indexando… {n} pistas", "done": "{n} pistas en la lista",
        "nothing": "Sin reproducción", "prev": "Anterior", "next": "Siguiente",
        "play": "Reproducir", "pause": "Pausar", "volume": "Volumen",
        "error": "Error de reproducción: {msg}", "pick_folder": "Elige una carpeta de música",
        "pick_files": "Elige archivos de audio",
    },
    "eng": {
        "nav": "Player", "add_folder": "Add folder", "add_files": "Add files",
        "clear": "Clear", "empty": "Add a folder or drop audio files here.",
        "scanning": "Indexing… {n} tracks", "done": "{n} tracks in list",
        "nothing": "Not playing", "prev": "Previous", "next": "Next",
        "play": "Play", "pause": "Pause", "volume": "Volume",
        "error": "Playback error: {msg}", "pick_folder": "Choose a music folder",
        "pick_files": "Choose audio files",
    },
}


def _lang() -> str:
    try:
        from Conf_idioma.idioma_manager import obtener_idioma

        return obtener_idioma()
    except Exception:
        return "esp"


def t(key: str, **kw) -> str:
    table = _STRINGS.get(_lang(), _STRINGS["eng"])
    text = table.get(key) or _STRINGS["eng"].get(key, key)
    return text.format(**kw) if kw else text
