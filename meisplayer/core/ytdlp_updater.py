"""Servicio de comprobación y actualización segura de yt-dlp (GitHub Releases)."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from typing import Optional, Tuple

from PySide6.QtCore import QObject, Signal

from meisplayer.core.paths import app_data_dir


class YtDlpUpdaterService(QObject):
    """
    Gestiona las actualizaciones de yt-dlp desde las releases oficiales de GitHub.

    - En ejecución desde Python (.venv / código fuente): descarga el paquete
      oficial (.whl) del release, verifica su SHA-256 contra SHA2-256SUMS,
      guarda respaldo de la versión anterior, instala con pip y revierte si
      la verificación posterior falla.
    - En ejecución compilada (sys.frozen): descarga yt-dlp.exe en la carpeta
      de datos del usuario, verifica su SHA-256, guarda copia .bak y revierte
      si el binario nuevo falla al ejecutarse.
    """

    RELEASES_API_URL = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"
    CHECK_INTERVAL_SECONDS = 24 * 60 * 60
    STORE_AUTO_KEY = "ytdlp_auto_update"
    STORE_LAST_CHECK_KEY = "ytdlp_last_check_ts"

    YOUTUBE_BREAKAGE_MARKERS = (
        "sign in to confirm",
        "unable to extract",
        "nsig extraction failed",
        "signature extraction failed",
        "http error 403",
        "requested format is not available",
        "unable to download api page",
        "js player",
        "sabr",
    )

    progress_changed = Signal(str)
    check_finished = Signal(bool, str, str)  # (updated, installed_version, message)

    def __init__(self, store=None, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._store = store
        self._lock = threading.Lock()
        self._busy = False

    # --- configuración ---
    @property
    def is_busy(self) -> bool:
        return self._busy

    def auto_update_enabled(self) -> bool:
        if self._store is None:
            return True
        val = self._store.get(self.STORE_AUTO_KEY, None)
        if val is None:
            self._store.set(self.STORE_AUTO_KEY, True)
            return True
        return bool(val)

    def set_auto_update_enabled(self, enabled: bool) -> None:
        if self._store is not None:
            self._store.set(self.STORE_AUTO_KEY, bool(enabled))

    def _last_check_ts(self) -> float:
        if self._store is None:
            return 0.0
        try:
            return float(self._store.get(self.STORE_LAST_CHECK_KEY, 0.0) or 0.0)
        except (TypeError, ValueError):
            return 0.0

    def _save_last_check_ts(self) -> None:
        if self._store is not None:
            self._store.set(self.STORE_LAST_CHECK_KEY, time.time())

    # --- rutas y versión instalada ---
    def user_bin_dir(self) -> str:
        path = os.path.join(app_data_dir(), "bin")
        os.makedirs(path, exist_ok=True)
        return path

    def user_binary_path(self) -> str:
        return os.path.join(self.user_bin_dir(), "yt-dlp.exe")

    def backup_dir(self) -> str:
        path = os.path.join(app_data_dir(), "yt_dlp_backups")
        os.makedirs(path, exist_ok=True)
        return path

    def get_installed_version(self) -> str:
        """Devuelve la versión instalada de yt-dlp (binario de usuario o paquete Python)."""
        if getattr(sys, "frozen", False):
            bin_path = self.user_binary_path()
            if os.path.isfile(bin_path):
                ver = self._query_binary_version(bin_path)
                if ver:
                    return ver
        try:
            import yt_dlp

            return str(getattr(yt_dlp.version, "__version__", "desconocida"))
        except Exception:
            return "no instalado"

    @staticmethod
    def _query_binary_version(binary_path: str) -> Optional[str]:
        try:
            creationflags = (
                subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            proc = subprocess.run(
                [binary_path, "--version"],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=creationflags,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip().splitlines()[0].strip()
        except Exception:
            pass
        return None

    @classmethod
    def is_youtube_breakage_error(cls, error_text: Optional[str]) -> bool:
        if not error_text:
            return False
        low = str(error_text).lower()
        return any(marker in low for marker in cls.YOUTUBE_BREAKAGE_MARKERS)

    # --- ejecución asíncrona ---
    def check_in_background_if_due(self) -> None:
        """Comprueba actualizaciones al arrancar como máximo una vez cada 24 horas."""
        if not self.auto_update_enabled():
            return
        if time.time() - self._last_check_ts() < self.CHECK_INTERVAL_SECONDS:
            return
        self.check_now_async(auto_apply=True)

    def check_now_async(self, auto_apply: bool = True) -> None:
        with self._lock:
            if self._busy:
                return
            self._busy = True

        threading.Thread(
            target=self._run_check_thread,
            args=(auto_apply,),
            name="ytdlp-updater",
            daemon=True,
        ).start()

    def _run_check_thread(self, auto_apply: bool) -> None:
        try:
            updated, version, message = self.check_and_update_sync(
                auto_apply=auto_apply
            )
            self.check_finished.emit(updated, version, message)
        except Exception as error:
            self.check_finished.emit(
                False,
                self.get_installed_version(),
                f"Error al comprobar actualización: {error}",
            )
        finally:
            with self._lock:
                self._busy = False

    # --- núcleo síncrono (también usable para reintento tras fallo de descarga) ---
    def check_and_update_sync(self, auto_apply: bool = True) -> Tuple[bool, str, str]:
        current_version = self.get_installed_version()
        self.progress_changed.emit("Comprobando releases oficiales de yt-dlp...")

        release = self._fetch_latest_release()
        self._save_last_check_ts()

        latest_version = str(release.get("tag_name", "")).strip()
        if not latest_version:
            return False, current_version, "No se pudo leer la versión más reciente."

        if self._normalize_ver(latest_version) == self._normalize_ver(current_version):
            return False, current_version, f"yt-dlp ya está actualizado ({current_version})."

        if not auto_apply:
            return (
                False,
                current_version,
                f"Nueva versión disponible: {latest_version} (actual: {current_version}).",
            )

        assets = release.get("assets") or []
        checksums = self._fetch_checksums(assets)

        if getattr(sys, "frozen", False):
            return self._update_binary_release(
                current_version, latest_version, assets, checksums
            )
        return self._update_python_package(
            current_version, latest_version, assets, checksums
        )

    def _fetch_latest_release(self) -> dict:
        req = urllib.request.Request(
            self.RELEASES_API_URL,
            headers={
                "User-Agent": "MeisPlayer-Updater",
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _fetch_checksums(self, assets: list) -> dict:
        checksum_asset = None
        for asset in assets:
            name = str(asset.get("name", ""))
            if name == "SHA2-256SUMS":
                checksum_asset = asset
                break
        if checksum_asset is None:
            return {}

        url = checksum_asset.get("browser_download_url")
        if not url:
            return {}
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "MeisPlayer-Updater"}
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            result = {}
            for line in raw.splitlines():
                parts = line.strip().split()
                if len(parts) >= 2:
                    digest = parts[0].strip().lower()
                    filename = parts[-1].lstrip("*").strip()
                    result[filename] = digest
            return result
        except Exception:
            return {}

    @staticmethod
    def _download_file(url: str, dest_path: str) -> None:
        req = urllib.request.Request(
            url, headers={"User-Agent": "MeisPlayer-Updater"}
        )
        with urllib.request.urlopen(req, timeout=60) as resp, open(
            dest_path, "wb"
        ) as out:
            shutil.copyfileobj(resp, out)

    @staticmethod
    def _sha256_file(path: str) -> str:
        digest = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                digest.update(chunk)
        return digest.hexdigest().lower()

    @staticmethod
    def _normalize_ver(version: str) -> str:
        return ".".join(str(int(p)) if p.isdigit() else p for p in version.strip().lstrip("v").split("."))

    def _update_binary_release(
        self,
        current_version: str,
        latest_version: str,
        assets: list,
        checksums: dict,
    ) -> Tuple[bool, str, str]:
        target_asset = next(
            (a for a in assets if a.get("name") == "yt-dlp.exe"), None
        )
        if target_asset is None:
            return False, current_version, "El release no incluye yt-dlp.exe."

        expected_sha = checksums.get("yt-dlp.exe")
        if not expected_sha:
            return (
                False,
                current_version,
                "No se encontró el checksum SHA-256 oficial; actualización cancelada.",
            )

        self.progress_changed.emit(f"Descargando yt-dlp {latest_version}...")
        bin_path = self.user_binary_path()
        tmp_path = bin_path + ".new"
        bak_path = bin_path + ".bak"

        try:
            self._download_file(target_asset["browser_download_url"], tmp_path)
            self.progress_changed.emit("Verificando integridad SHA-256...")
            actual_sha = self._sha256_file(tmp_path)
            if actual_sha != expected_sha:
                os.remove(tmp_path)
                return (
                    False,
                    current_version,
                    "Error de integridad (SHA-256 no coincide). Se conservó la versión anterior.",
                )

            if os.path.isfile(bin_path):
                shutil.copy2(bin_path, bak_path)
            os.replace(tmp_path, bin_path)

            verified = self._query_binary_version(bin_path)
            if not verified:
                raise RuntimeError("El binario nuevo no respondió a --version.")
            return True, verified, f"yt-dlp actualizado a {verified}."
        except Exception as error:
            if os.path.isfile(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            if os.path.isfile(bak_path):
                shutil.copy2(bak_path, bin_path)
            return (
                False,
                self.get_installed_version(),
                f"Falló la actualización ({error}); se restauró la versión anterior.",
            )

    def _update_python_package(
        self,
        current_version: str,
        latest_version: str,
        assets: list,
        checksums: dict,
    ) -> Tuple[bool, str, str]:
        # Busca el wheel oficial o el tarball en los assets de GitHub Releases.
        pkg_asset = next(
            (
                a
                for a in assets
                if str(a.get("name", "")).endswith(".whl")
                and "yt_dlp" in str(a.get("name", "")).lower()
            ),
            None,
        )
        if pkg_asset is None:
            pkg_asset = next(
                (a for a in assets if str(a.get("name", "")) == "yt-dlp.tar.gz"),
                None,
            )

        backup_meta = os.path.join(self.backup_dir(), "previous_version.txt")
        try:
            with open(backup_meta, "w", encoding="utf-8") as f:
                f.write(current_version)
        except OSError:
            pass

        creationflags = (
            subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        )
        tmp_dir = tempfile.mkdtemp(prefix="meis_ytdlp_")
        try:
            install_target = f"yt-dlp=={latest_version}"
            if pkg_asset is not None and pkg_asset.get("browser_download_url"):
                asset_name = str(pkg_asset["name"])
                local_pkg = os.path.join(tmp_dir, asset_name)
                self.progress_changed.emit(f"Descargando {asset_name}...")
                self._download_file(pkg_asset["browser_download_url"], local_pkg)

                expected_sha = checksums.get(asset_name)
                if expected_sha:
                    self.progress_changed.emit("Verificando integridad SHA-256...")
                    actual_sha = self._sha256_file(local_pkg)
                    if actual_sha != expected_sha:
                        return (
                            False,
                            current_version,
                            "El checksum SHA-256 no coincide. Actualización cancelada.",
                        )
                install_target = local_pkg

            self.progress_changed.emit(f"Instalando yt-dlp {latest_version}...")
            cmd = [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-deps",
                "--force-reinstall",
                install_target,
            ]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
                creationflags=creationflags,
            )
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or "pip falló")

            # Verifica que el paquete instalado arranque correctamente en un subproceso limpio.
            verify = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "import yt_dlp; print(yt_dlp.version.__version__)",
                ],
                capture_output=True,
                text=True,
                timeout=20,
                creationflags=creationflags,
            )
            if verify.returncode != 0 or not verify.stdout.strip():
                raise RuntimeError("La verificación del nuevo yt-dlp falló.")

            new_version = verify.stdout.strip().splitlines()[-1].strip()
            self._reload_yt_dlp_module()
            return True, new_version, f"yt-dlp actualizado a {new_version}."
        except Exception as error:
            self.progress_changed.emit("Revirtiendo a la versión anterior...")
            if current_version and current_version not in ("desconocida", "no instalado"):
                try:
                    subprocess.run(
                        [
                            sys.executable,
                            "-m",
                            "pip",
                            "install",
                            "--no-deps",
                            "--force-reinstall",
                            f"yt-dlp=={current_version}",
                        ],
                        capture_output=True,
                        text=True,
                        timeout=120,
                        creationflags=creationflags,
                    )
                    self._reload_yt_dlp_module()
                except Exception:
                    pass
            return (
                False,
                self.get_installed_version(),
                f"Falló la actualización ({error}). Se restauró la versión anterior.",
            )
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    @staticmethod
    def _reload_yt_dlp_module() -> None:
        for mod_name in list(sys.modules.keys()):
            if mod_name == "yt_dlp" or mod_name.startswith("yt_dlp."):
                sys.modules.pop(mod_name, None)
        try:
            import yt_dlp  # noqa: F401
        except Exception:
            pass