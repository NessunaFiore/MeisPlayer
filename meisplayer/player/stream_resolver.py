"""Resolución de flujos de audio en streaming con yt-dlp, renovación y caché temp acotada."""

import hashlib
import os
import shutil
import threading
import time
from typing import Dict, Optional, Tuple
import yt_dlp

from meisplayer.core.paths import app_data_dir
from meisplayer.integrations.youtube_auth import youtube_auth_service


class StreamResolverService:
    """
    Resuelve URLs de audio de streaming mediante yt-dlp (sin anuncios y sin
    guardar en biblioteca ni en historial).

    - Mantiene caché en memoria de URLs resueltas con TTL para renovarlas si caducan.
    - Administra una carpeta temporal con límite estricto (por defecto 100 MB).
    - Limpia archivos temporales al iniciar, al terminar cada pista y al cerrar la app.
    """

    MAX_TEMP_BYTES = 100 * 1024 * 1024  # 100 MB
    URL_TTL_SECONDS = 1800  # 30 minutos antes de considerar posible caducidad

    def __init__(self, max_temp_bytes: int = MAX_TEMP_BYTES) -> None:
        self._max_temp_bytes = max(10 * 1024 * 1024, int(max_temp_bytes))
        self._lock = threading.RLock()
        self._url_cache: Dict[str, Tuple[str, float]] = {}
        self._memory_buffers: Dict[str, bytes] = {}
        self._temp_dir = os.path.join(app_data_dir(), "streaming_temp")
        os.makedirs(self._temp_dir, exist_ok=True)
        self.cleanup_temp_files()

    @property
    def temp_dir(self) -> str:
        return self._temp_dir

    def cleanup_temp_files(self, keep_key: Optional[str] = None) -> None:
        """Elimina archivos temporales de streaming (salvo keep_key si se indica)."""
        with self._lock:
            if not keep_key:
                self._memory_buffers.clear()
            else:
                for k in [k for k in self._memory_buffers if k != keep_key]:
                    self._memory_buffers.pop(k, None)

            if not os.path.isdir(self._temp_dir):
                os.makedirs(self._temp_dir, exist_ok=True)
                return

            for name in os.listdir(self._temp_dir):
                if keep_key and name.startswith(keep_key):
                    continue
                full_path = os.path.join(self._temp_dir, name)
                try:
                    if os.path.isfile(full_path) or os.path.islink(full_path):
                        os.remove(full_path)
                    elif os.path.isdir(full_path):
                        shutil.rmtree(full_path, ignore_errors=True)
                except OSError:
                    pass

    def enforce_temp_limit(self) -> None:
        """Garantiza que la carpeta temporal nunca supere el límite configurado (100 MB)."""
        with self._lock:
            if not os.path.isdir(self._temp_dir):
                return
            files = []
            total = 0
            for name in os.listdir(self._temp_dir):
                p = os.path.join(self._temp_dir, name)
                if os.path.isfile(p):
                    try:
                        st = os.stat(p)
                        files.append((st.st_mtime, st.st_size, p))
                        total += st.st_size
                    except OSError:
                        pass
            if total <= self._max_temp_bytes:
                return
            files.sort(key=lambda item: item[0])
            for _mtime, size, p in files:
                if total <= self._max_temp_bytes:
                    break
                try:
                    os.remove(p)
                    total -= size
                except OSError:
                    pass

    def invalidate(self, source_url: str) -> None:
        if not source_url:
            return
        with self._lock:
            self._url_cache.pop(source_url, None)
            key = self._cache_key(source_url)
            self._memory_buffers.pop(key, None)

    def resolve_audio_url(
        self,
        source_url: str,
        force_refresh: bool = False,
    ) -> str:
        """
        Obtiene un archivo temporal de audio completo mediante yt-dlp (descarga
        por bloques HTTP estable en streaming_temp, tope 100 MB) para evitar
        por completo los errores `partial file / Demuxing failed -5 I/O error`
        de FFmpeg sobre streams HTTP crudos de YouTube.
        """
        if not source_url:
            raise ValueError("URL de origen vacía para resolver streaming.")

        key = self._cache_key(source_url)
        now = time.monotonic()
        with self._lock:
            if not force_refresh and source_url in self._url_cache:
                cached_target, ts = self._url_cache[source_url]
                if cached_target and (now - ts) < self.URL_TTL_SECONDS:
                    if os.path.isfile(cached_target) or cached_target.startswith("http"):
                        return cached_target

        os.makedirs(self._temp_dir, exist_ok=True)
        out_tmpl = os.path.join(self._temp_dir, f"{key}.%(ext)s")

        # Si ya existe en carpeta temporal y no se fuerza renovación, reutilizar al instante
        if not force_refresh:
            existing = self._find_temp_file(key)
            if existing:
                with self._lock:
                    self._url_cache[source_url] = (existing, time.monotonic())
                return existing

        last_error: Optional[Exception] = None
        downloaded_path: Optional[str] = None
        for attempt in range(2):
            with youtube_auth_service.ytdlp_cookiefile() as cookiefile:
                ydl_opts = {
                    "format": "bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best",
                    "outtmpl": out_tmpl,
                    "quiet": True,
                    "no_warnings": True,
                    "noplaylist": True,
                    "overwrites": True,
                    "nopart": True,
                    "socket_timeout": 15,
                    "retries": 3,
                    "fragment_retries": 3,
                    "extractor_retries": 2,
                }
                if cookiefile:
                    ydl_opts["cookiefile"] = cookiefile

                try:
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        info = ydl.extract_info(source_url, download=True)
                        if info:
                            cand = ydl.prepare_filename(info)
                            if cand and os.path.isfile(cand):
                                downloaded_path = cand
                    if not downloaded_path:
                        downloaded_path = self._find_temp_file(key)
                    if downloaded_path and os.path.isfile(downloaded_path):
                        last_error = None
                        break
                except Exception as error:
                    last_error = error
                    if attempt == 0:
                        time.sleep(0.5)
                        continue
                    youtube_auth_service.notify_possible_expiration(str(error))

        if not downloaded_path or not os.path.isfile(downloaded_path):
            raise RuntimeError(
                f"Error al preparar flujo de audio: {last_error or 'archivo no disponible'}"
            ) from last_error

        with self._lock:
            self._url_cache[source_url] = (downloaded_path, time.monotonic())
            self.enforce_temp_limit()
        return downloaded_path

    def _find_temp_file(self, key: str) -> Optional[str]:
        if not os.path.isdir(self._temp_dir):
            return None
        for fname in os.listdir(self._temp_dir):
            if fname.startswith(f"{key}.") and not fname.endswith(".part"):
                full = os.path.join(self._temp_dir, fname)
                if os.path.isfile(full) and os.path.getsize(full) > 0:
                    return full
        return None

    def preload_next(self, source_url: str) -> None:
        """Resuelve y guarda en caché de memoria la URL de la siguiente pista."""
        if not source_url:
            return
        try:
            resolved = self.resolve_audio_url(source_url, force_refresh=False)
            key = self._cache_key(source_url)
            snippet = resolved.encode("utf-8")
            with self._lock:
                self._memory_buffers[key] = snippet
                self.enforce_temp_limit()
        except Exception:
            pass

    @staticmethod
    def _cache_key(source_url: str) -> str:
        return hashlib.sha1(source_url.encode("utf-8")).hexdigest()[:16]


stream_resolver = StreamResolverService()