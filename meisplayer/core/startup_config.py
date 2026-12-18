import json
import os
from typing import Any

from Downloader import MODO_API, MODO_SIN_API, obtener_ruta_config


class StartupConfigManager:
    """
    Administra la configuración inicial en el arranque.

    En el primer arranque crea una configuración preestablecida SIN API key
    de Spotify (modo scraping), preservando cualquier configuración válida
    de API key existente y permitiendo cambiar de modo desde Configuración.
    """

    def __init__(self, config_path: str | None = None) -> None:
        self._config_path = config_path or obtener_ruta_config()

    @property
    def config_path(self) -> str:
        return self._config_path

    def ensure_ready_config(self) -> dict[str, Any]:
        """
        Asegura que el archivo de configuración exista y sea utilizable
        inmediatamente al arrancar sin bloquear con un asistente inicial.
        """
        if not os.path.exists(self._config_path):
            default_data = self._build_default_config()
            self._write_config(default_data)
            return default_data

        config_data = self._read_config()
        if self._needs_fallback_to_sin_api(config_data):
            config_data["SPOTIFY_MODE"] = MODO_SIN_API
            config_data.pop("API_KEYS_SETUP_PENDING", None)
            self._write_config(config_data)

        return config_data

    @staticmethod
    def _build_default_config() -> dict[str, Any]:
        return {
            "SPOTIFY_MODE": MODO_SIN_API,
        }

    @staticmethod
    def _needs_fallback_to_sin_api(config_data: dict[str, Any]) -> bool:
        if config_data.get("API_KEYS_SETUP_PENDING"):
            return True

        mode = config_data.get("SPOTIFY_MODE")
        if mode == MODO_SIN_API:
            return False
        if mode == MODO_API:
            has_keys = all(
                isinstance(config_data.get(key), str) and config_data[key].strip()
                for key in ("CLIENT_ID", "CLIENT_SECRET")
            )
            return not has_keys
        return True

    def _read_config(self) -> dict[str, Any]:
        with open(self._config_path, "r", encoding="utf-8") as config_file:
            data = json.load(config_file)
        if not isinstance(data, dict):
            raise ValueError("El archivo de configuración no contiene un objeto JSON.")
        return data

    def _write_config(self, data: dict[str, Any]) -> None:
        parent_dir = os.path.dirname(self._config_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        with open(self._config_path, "w", encoding="utf-8") as config_file:
            json.dump(data, config_file, ensure_ascii=False, indent=4)