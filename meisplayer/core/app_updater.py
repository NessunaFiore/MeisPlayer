"""Servicio POO de actualización automática de Mei's Player desde GitHub Releases."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from typing import Optional
import urllib.error
import urllib.request

from PySide6.QtCore import QObject, QSettings, Signal

APP_VERSION = "5.0"
GITHUB_REPO = "NessunaFiore/MeisPlayer"
LATEST_RELEASE_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"


@dataclass(frozen=True)
class AppUpdateInfo:
    """Metadatos de la última release publicada en GitHub."""

    tag_name: str
    version: str
    asset_name: str
    download_url: str
    release_notes: str = ""
    html_url: str = ""


def normalize_version(raw: str) -> str:
    """Normaliza etiquetas como 'v5.1.0' o 'MeisPlayer 5.1' a '5.1.0'."""
    cleaned = (raw or "").strip()
    cleaned = re.sub(r"^[vV]\s*", "", cleaned)
    return cleaned


def is_different_version(current_version: str, remote_version: str) -> bool:
    """Devuelve True si la versión remota es distinta a la instalada."""
    cur = normalize_version(current_version).casefold()
    rem = normalize_version(remote_version).casefold()
    return bool(rem) and cur != rem


class AppUpdaterService(QObject):
    """
    Comprueba la última release de GitHub (`NessunaFiore/MeisPlayer`), descarga
    el `.exe` más reciente si la versión es distinta a la actual y lanza su
    instalación en Windows sin bloquear la interfaz.
    """

    progress_changed = Signal(int, str)  # (porcentaje 0..100, mensaje)
    check_finished = Signal(bool, object, str)  # (update_available, AppUpdateInfo | None, mensaje)
    install_ready = Signal(str)  # ruta al .exe descargado listo para ejecutar
    update_failed = Signal(str)  # mensaje de error

    def __init__(
        self,
        current_version: str = APP_VERSION,
        repo: str = GITHUB_REPO,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._current_version = current_version
        self._repo = repo
        self._busy = False
        self._lock = threading.Lock()

    @property
    def current_version(self) -> str:
        return self._current_version

    def auto_update_enabled(self) -> bool:
        settings = QSettings("MeiPlayer", "MeiPlayer")
        raw = settings.value("app_auto_update", True)
        if isinstance(raw, str):
            return raw.strip().lower() in ("1", "true", "yes", "on")
        return bool(raw)

    def set_auto_update_enabled(self, enabled: bool) -> None:
        settings = QSettings("MeiPlayer", "MeiPlayer")
        settings.setValue("app_auto_update", bool(enabled))
        settings.sync()

    def fetch_latest_release(self) -> Optional[AppUpdateInfo]:
        """Consulta la API pública de GitHub Releases y busca el asset `.exe`."""
        api_url = f"https://api.github.com/repos/{self._repo}/releases/latest"
        req = urllib.request.Request(
            api_url,
            headers={
                "User-Agent": f"MeisPlayer/{self._current_version}",
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        tag = str(data.get("tag_name") or data.get("name") or "").strip()
        version = normalize_version(tag)
        if not version:
            return None

        assets = data.get("assets") or []
        exe_asset = None
        for asset in assets:
            name = str(asset.get("name") or "")
            if name.lower().endswith(".exe") and asset.get("browser_download_url"):
                exe_asset = asset
                # Prioriza instaladores si existen varios .exe
                if "setup" in name.lower() or "installer" in name.lower():
                    break

        if exe_asset is None:
            return AppUpdateInfo(
                tag_name=tag,
                version=version,
                asset_name="",
                download_url="",
                release_notes=str(data.get("body") or ""),
                html_url=str(data.get("html_url") or ""),
            )

        return AppUpdateInfo(
            tag_name=tag,
            version=version,
            asset_name=str(exe_asset.get("name") or "MeisPlayer_update.exe"),
            download_url=str(exe_asset.get("browser_download_url") or ""),
            release_notes=str(data.get("body") or ""),
            html_url=str(data.get("html_url") or ""),
        )

    def check_now_async(self, auto_install: bool = False) -> None:
        with self._lock:
            if self._busy:
                return
            self._busy = True

        threading.Thread(
            target=self._check_worker,
            args=(auto_install,),
            name="meisplayer-app-update-check",
            daemon=True,
        ).start()

    def _check_worker(self, auto_install: bool) -> None:
        try:
            self.progress_changed.emit(0, "Buscando nueva versión en GitHub...")
            info = self.fetch_latest_release()
            if info is None:
                self._finish_busy()
                self.check_finished.emit(False, None, "No se encontraron releases publicadas en GitHub.")
                return

            if not is_different_version(self._current_version, info.version):
                self._finish_busy()
                self.check_finished.emit(
                    False,
                    info,
                    f"Ya tienes la última versión ({self._current_version}).",
                )
                return

            if not info.download_url:
                self._finish_busy()
                self.check_finished.emit(
                    True,
                    info,
                    f"Versión {info.version} disponible en GitHub (sin archivo .exe adjunto).",
                )
                return

            if auto_install:
                self._download_and_prepare(info)
            else:
                self._finish_busy()
                self.check_finished.emit(
                    True,
                    info,
                    f"Nueva versión disponible: {info.version} ({info.asset_name}).",
                )
        except urllib.error.HTTPError as err:
            self._finish_busy()
            if err.code == 404:
                self.check_finished.emit(False, None, "Aún no hay releases publicadas en GitHub.")
            else:
                self.update_failed.emit(f"Error al consultar GitHub (HTTP {err.code}).")
        except Exception as error:
            self._finish_busy()
            self.update_failed.emit(f"No se pudo comprobar actualizaciones: {error}")

    def download_and_install_async(self, info: AppUpdateInfo) -> None:
        with self._lock:
            if self._busy:
                return
            self._busy = True

        threading.Thread(
            target=self._download_and_prepare,
            args=(info,),
            name="meisplayer-app-update-download",
            daemon=True,
        ).start()

    def _download_and_prepare(self, info: AppUpdateInfo) -> None:
        try:
            safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", info.asset_name or f"MeisPlayer_{info.version}.exe")
            dest_path = os.path.join(tempfile.gettempdir(), f"MeisPlayer_update_{safe_name}")
            tmp_path = dest_path + ".part"

            self.progress_changed.emit(2, f"Descargando versión {info.version}...")
            req = urllib.request.Request(
                info.download_url,
                headers={"User-Agent": f"MeisPlayer/{self._current_version}"},
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                total = int(resp.headers.get("Content-Length") or 0)
                downloaded = 0
                with open(tmp_path, "wb") as out:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        out.write(chunk)
                        downloaded += len(chunk)
                        if total > 0:
                            pct = max(2, min(99, int((downloaded * 100) / total)))
                            mb_done = downloaded / (1024 * 1024)
                            mb_tot = total / (1024 * 1024)
                            self.progress_changed.emit(
                                pct,
                                f"Descargando {info.version}: {mb_done:.1f} / {mb_tot:.1f} MB ({pct}%)",
                            )

            if os.path.isfile(dest_path):
                try:
                    os.remove(dest_path)
                except OSError:
                    pass
            os.replace(tmp_path, dest_path)

            self.progress_changed.emit(100, f"Descarga completada ({info.version}). Iniciando instalador...")
            self._finish_busy()
            self.install_ready.emit(dest_path)
        except Exception as error:
            self._finish_busy()
            self.update_failed.emit(f"Error al descargar la actualización: {error}")

    @staticmethod
    def launch_installer(exe_path: str) -> None:
        """Lanza el ejecutable/instalador descargado en Windows."""
        if not exe_path or not os.path.isfile(exe_path):
            raise FileNotFoundError(f"Instalador no encontrado: {exe_path}")
        if sys.platform == "win32":
            os.startfile(exe_path)  # Permite elevación UAC si es instalador
        else:
            subprocess.Popen([exe_path])

    def _finish_busy(self) -> None:
        with self._lock:
            self._busy = False
