"""Gestión nativa del inicio automático con Windows (HKCU\\...\\Run)."""

import os
import sys
from typing import Optional

try:
    import winreg
except ImportError:  # pragma: no cover - fuera de Windows
    winreg = None  # type: ignore[assignment]


class WindowsStartupService:
    """
    Administra la entrada de inicio de sesión del usuario actual en Windows.

    Por defecto está desactivado (no crea ninguna entrada hasta que el usuario
    active explícitamente el interruptor en Configuración).
    """

    RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
    APP_VALUE_NAME = "MeisPlayer"
    STORE_KEY = "start_with_windows"

    def __init__(self, store=None, app_name: str = APP_VALUE_NAME) -> None:
        self._store = store
        self._app_name = app_name

    @property
    def is_supported(self) -> bool:
        return sys.platform == "win32" and winreg is not None

    def build_launch_command(self) -> str:
        """Construye el comando exacto para iniciar la app (compilada o en Python)."""
        if getattr(sys, "frozen", False):
            return f'"{os.path.abspath(sys.executable)}"'

        python_exe = os.path.abspath(sys.executable)
        pythonw_exe = os.path.join(os.path.dirname(python_exe), "pythonw.exe")
        interpreter = pythonw_exe if os.path.isfile(pythonw_exe) else python_exe
        project_root = os.path.dirname(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        )
        main_script = os.path.join(project_root, "Main.py")
        return f'"{interpreter}" "{main_script}"'

    def is_enabled(self) -> bool:
        """
        Devuelve el estado real del inicio automático.
        Si no hay entrada en el registro de Windows, retorna False (apagado por defecto).
        """
        if self.is_supported:
            reg_enabled = self._read_registry_entry() is not None
            if self._store is not None:
                saved = self._store.get(self.STORE_KEY, None)
                if saved is None:
                    self._store.set(self.STORE_KEY, reg_enabled)
            return reg_enabled

        if self._store is not None:
            return bool(self._store.get(self.STORE_KEY, False))
        return False

    def set_enabled(self, enabled: bool) -> bool:
        """Activa o desactiva la entrada en el registro de Windows y persiste el ajuste."""
        target = bool(enabled)
        if not self.is_supported:
            if self._store is not None:
                self._store.set(self.STORE_KEY, False)
            return False

        if target:
            self._write_registry_entry(self.build_launch_command())
        else:
            self._delete_registry_entry()

        if self._store is not None:
            self._store.set(self.STORE_KEY, target)
        return target

    def _read_registry_entry(self) -> Optional[str]:
        if not self.is_supported:
            return None
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                self.RUN_KEY_PATH,
                0,
                winreg.KEY_READ,
            ) as key:
                value, _reg_type = winreg.QueryValueEx(key, self._app_name)
                return str(value) if value else None
        except FileNotFoundError:
            return None
        except OSError:
            return None

    def _write_registry_entry(self, command: str) -> None:
        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER,
            self.RUN_KEY_PATH,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            winreg.SetValueEx(
                key,
                self._app_name,
                0,
                winreg.REG_SZ,
                command,
            )

    def _delete_registry_entry(self) -> None:
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                self.RUN_KEY_PATH,
                0,
                winreg.KEY_SET_VALUE,
            ) as key:
                winreg.DeleteValue(key, self._app_name)
        except FileNotFoundError:
            return