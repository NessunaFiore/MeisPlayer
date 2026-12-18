"""Servicio único de traducciones (unifica Conf_idioma y meisplayer/ui/strings)."""

from typing import Dict


class I18nService:
    """
    Fuente única de textos traducidos para toda la aplicación (esp, eng, prt, itl).
    Consulta primero el diccionario unificado de meisplayer y cae a Conf_idioma.
    """

    def current_language(self) -> str:
        try:
            from Conf_idioma.idioma_manager import obtener_idioma

            return obtener_idioma()
        except Exception:
            return "esp"

    def tr(self, key: str, **kwargs) -> str:
        # 1. Diccionario de meisplayer (reproductor, temas, streaming, menú contextual, etc.)
        try:
            from meisplayer.ui.strings import _STRINGS

            lang = self.current_language()
            table: Dict[str, str] = _STRINGS.get(lang) or _STRINGS.get("eng", {})
            if key in table:
                text = table[key]
                return text.format(**kwargs) if kwargs else text
            if key in _STRINGS.get("eng", {}):
                text = _STRINGS["eng"][key]
                return text.format(**kwargs) if kwargs else text
        except Exception:
            pass

        # 2. Diccionario legado Conf_idioma
        try:
            from Conf_idioma.idioma_manager import tr as legacy_tr

            return legacy_tr(key, **kwargs)
        except Exception:
            return key


i18n = I18nService()


def tr(key: str, **kwargs) -> str:
    return i18n.tr(key, **kwargs)
