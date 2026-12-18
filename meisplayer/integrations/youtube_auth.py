"""Autenticación local de YouTube/YouTube Music con cifrado DPAPI de Windows."""

from contextlib import contextmanager
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import os
import tempfile
import threading
import time
import uuid
from typing import Dict, Iterator, List, Optional, Tuple

from PySide6.QtCore import QObject, Signal
from ytmusicapi import YTMusic

from meisplayer.core.paths import app_data_dir
from meisplayer.integrations.google_oauth import GoogleOAuthClient

try:
    import winreg
except ImportError:  # pragma: no cover - Windows-only project
    winreg = None  # type: ignore[assignment]


@dataclass(frozen=True)
class DetectedBrowser:
    """Navegador predeterminado de Windows mapeado al identificador de yt-dlp."""

    ytdlp_key: str
    display_name: str
    prog_id: str


class _SilentYdlLogger:
    """Logger silencioso para evitar imprimir cookies o trazas en consola."""

    def debug(self, msg: str) -> None:
        pass

    def info(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        pass

    def error(self, msg: str) -> None:
        pass


class WindowsDefaultBrowserDetector:
    """Detecta el navegador predeterminado del sistema en Windows desde el Registro."""

    _USER_CHOICE_PATHS = (
        r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice",
        r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice",
    )

    _PROGID_MAP = (
        (("chromehtml", "googlechrome"), "chrome", "Google Chrome"),
        (("msedgehtm", "microsoftedge"), "edge", "Microsoft Edge"),
        (("firefoxurl", "firefoxhtml"), "firefox", "Mozilla Firefox"),
        (("bravehtml", "brave"), "brave", "Brave"),
        (("operastable", "operagxstable", "opera"), "opera", "Opera"),
        (("vivaldihtm", "vivaldi"), "vivaldi", "Vivaldi"),
        (("chromiumhtm", "chromium"), "chromium", "Chromium"),
        (("whale",), "whale", "Naver Whale"),
    )

    @classmethod
    def map_prog_id(cls, prog_id: str) -> Optional[DetectedBrowser]:
        """Traduce un ProgId de Windows al identificador compatible con yt-dlp."""
        cleaned = (prog_id or "").strip()
        if not cleaned:
            return None
        low = cleaned.lower()
        for prefixes, key, display in cls._PROGID_MAP:
            if any(low.startswith(p) or p in low for p in prefixes):
                return DetectedBrowser(ytdlp_key=key, display_name=display, prog_id=cleaned)
        return None

    @classmethod
    def detect(cls) -> Optional[DetectedBrowser]:
        """Consulta el registro de Windows y devuelve el navegador predeterminado."""
        if winreg is None:
            return None
        for subkey in cls._USER_CHOICE_PATHS:
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey) as key:
                    prog_id, _ = winreg.QueryValueEx(key, "ProgId")
                    detected = cls.map_prog_id(str(prog_id or ""))
                    if detected is not None:
                        return detected
            except OSError:
                continue
        return None


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


class SecureCookieVault:
    """
    Guarda y recupera cookies de sesión cifradas únicamente en este equipo.

    En Windows utiliza CryptProtectData / CryptUnprotectData (DPAPI ligado al
    usuario actual de Windows). Nunca escribe cookies en texto plano dentro
    del repositorio ni en archivos de log.
    """

    def __init__(self, vault_path: Optional[str] = None) -> None:
        self._vault_path = vault_path or os.path.join(
            app_data_dir(), "yt_session.bin"
        )

    @property
    def vault_path(self) -> str:
        return self._vault_path

    def exists(self) -> bool:
        return os.path.isfile(self._vault_path)

    def save(self, payload: dict) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        encrypted = self._protect_bytes(raw)
        parent = os.path.dirname(self._vault_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        tmp_path = self._vault_path + ".tmp"
        with open(tmp_path, "wb") as f:
            f.write(encrypted)
        os.replace(tmp_path, self._vault_path)

    def load(self) -> Optional[dict]:
        if not os.path.isfile(self._vault_path):
            return None
        try:
            with open(self._vault_path, "rb") as f:
                encrypted = f.read()
            if not encrypted:
                return None
            raw = self._unprotect_bytes(encrypted)
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    def delete(self) -> None:
        if os.path.isfile(self._vault_path):
            try:
                os.remove(self._vault_path)
            except OSError:
                pass

    @staticmethod
    def _protect_bytes(data: bytes) -> bytes:
        if os.name != "nt":
            return data
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32

        buf = ctypes.create_string_buffer(data, len(data))
        blob_in = _DATA_BLOB(len(data), buf)
        blob_out = _DATA_BLOB()

        if not crypt32.CryptProtectData(
            ctypes.byref(blob_in),
            "MeisPlayerYouTubeSession",
            None,
            None,
            None,
            0,
            ctypes.byref(blob_out),
        ):
            raise OSError("Windows DPAPI no pudo cifrar la sesión de YouTube.")

        try:
            return ctypes.string_at(blob_out.pbData, blob_out.cbData)
        finally:
            kernel32.LocalFree(blob_out.pbData)

    @staticmethod
    def _unprotect_bytes(data: bytes) -> bytes:
        if os.name != "nt":
            return data
        crypt32 = ctypes.windll.crypt32
        kernel32 = ctypes.windll.kernel32

        buf = ctypes.create_string_buffer(data, len(data))
        blob_in = _DATA_BLOB(len(data), buf)
        blob_out = _DATA_BLOB()

        if not crypt32.CryptUnprotectData(
            ctypes.byref(blob_in),
            None,
            None,
            None,
            None,
            0,
            ctypes.byref(blob_out),
        ):
            raise OSError("Windows DPAPI no pudo descifrar la sesión de YouTube.")

        try:
            return ctypes.string_at(blob_out.pbData, blob_out.cbData)
        finally:
            kernel32.LocalFree(blob_out.pbData)


class ProvisionalPlaylistStore:
    """
    Almacenamiento local provisional para playlists importadas de YouTube Music.

    En el Hito 6 estas playlists se migrarán automáticamente al sistema unificado
    de PlaylistService sin perder nombre, portada ni canciones.
    """

    def __init__(self, path: Optional[str] = None) -> None:
        self._path = path or os.path.join(
            app_data_dir(), "imported_ytmusic_playlists.json"
        )

    @property
    def path(self) -> str:
        return self._path

    def load_all(self) -> List[dict]:
        if not os.path.isfile(self._path):
            return []
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    def upsert_playlist(self, playlist: dict) -> dict:
        items = self.load_all()
        yt_id = playlist.get("ytmusic_playlist_id")
        if yt_id:
            items = [p for p in items if p.get("ytmusic_playlist_id") != yt_id]
        record = {
            "id": playlist.get("id") or uuid.uuid4().hex,
            "ytmusic_playlist_id": yt_id or "",
            "name": playlist.get("name") or "Playlist de YouTube Music",
            "cover_url": playlist.get("cover_url") or "",
            "imported_at": datetime.now().isoformat(timespec="seconds"),
            "tracks": playlist.get("tracks") or [],
        }
        items.insert(0, record)
        self._save(items)
        return record

    def export_to_file(self, dest_path: str) -> int:
        items = self.load_all()
        with open(dest_path, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
        return len(items)

    def _save(self, items: List[dict]) -> None:
        parent = os.path.dirname(self._path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)


class YouTubeAuthService(QObject):
    """
    Servicio central de sesión de YouTube / YouTube Music.

    - Almacena cookies cifradas con SecureCookieVault.
    - Provee un cookiefile temporal (borrado automáticamente al terminar) para yt-dlp.
    - Construye clientes YTMusic autenticados en memoria.
    - Detecta caducidad y lista/importa playlists de la cuenta.
    """

    session_changed = Signal(bool, str)  # (connected, message)
    session_expired = Signal(str)

    AUTH_ERROR_MARKERS = (
        "sign in to confirm",
        "login required",
        "cookies are no longer valid",
        "authentication",
        "http error 401",
        "confirm you're not a bot",
    )

    DEFAULT_USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._lock = threading.RLock()
        self._vault = SecureCookieVault()
        self.oauth_client = GoogleOAuthClient()
        self.playlist_store = ProvisionalPlaylistStore()
        self._session_data: Optional[dict] = None
        self._expired_notified = False
        self._load_cached_session()

    def _load_cached_session(self) -> None:
        with self._lock:
            data = self._vault.load()
            if data and (
                self._has_oauth_tokens(data)
                or self._has_auth_cookies(data.get("cookies") or [])
            ):
                self._session_data = data
            else:
                self._session_data = None

    @staticmethod
    def _has_oauth_tokens(data: Optional[dict]) -> bool:
        if not isinstance(data, dict):
            return False
        oauth = data.get("oauth")
        if not isinstance(oauth, dict):
            return False
        return bool(oauth.get("access_token") or oauth.get("refresh_token"))

    @staticmethod
    def _has_auth_cookies(cookies: List[dict]) -> bool:
        names = {str(c.get("name", "")) for c in cookies if isinstance(c, dict)}
        has_sapisid = bool(names & {"SAPISID", "__Secure-3PAPISID", "__Secure-1PAPISID"})
        has_sid = bool(names & {"SID", "__Secure-3PSID", "__Secure-1PSID", "HSID"})
        return has_sapisid and has_sid

    def is_oauth_authenticated(self) -> bool:
        with self._lock:
            return self._has_oauth_tokens(self._session_data)

    def is_authenticated(self) -> bool:
        with self._lock:
            if self._session_data is None:
                return False
            return self._has_oauth_tokens(self._session_data) or self._has_auth_cookies(
                self._session_data.get("cookies") or []
            )

    def is_expired_by_timestamp(self) -> bool:
        with self._lock:
            if not self._session_data:
                return False
            if self._has_oauth_tokens(self._session_data):
                oauth = self._session_data.get("oauth") or {}
                if oauth.get("refresh_token"):
                    return False
                exp = int(oauth.get("expires_at") or 0)
                return bool(exp and exp < time.time())
            cookies = self._session_data.get("cookies") or []
            now = time.time()
            auth_names = {"SAPISID", "__Secure-3PAPISID", "SID", "__Secure-3PSID"}
            for c in cookies:
                if c.get("name") in auth_names:
                    exp = c.get("expires")
                    if isinstance(exp, (int, float)) and exp > 0 and exp < now:
                        return True
            return False

    def status_summary(self) -> str:
        if not self.is_authenticated():
            return "Desconectado"
        if self.is_expired_by_timestamp():
            return "Sesión caducada (vuelve a iniciar sesión)"
        if self.is_oauth_authenticated():
            oauth = (self._session_data or {}).get("oauth") or {}
            channel = str(oauth.get("channel_name") or "").strip()
            if channel:
                return f"Conectado como {channel}"
            return "Conectado con Google"
        saved_at = (self._session_data or {}).get("saved_at", "")
        browser = (self._session_data or {}).get("browser_name", "")
        via = f" vía {browser}" if browser else ""
        if saved_at:
            try:
                dt = datetime.fromisoformat(saved_at)
                return f"Conectado{via} ({dt.strftime('%d/%m/%Y %H:%M')})"
            except ValueError:
                pass
        return f"Conectado{via}"

    def login_with_google_oauth(
        self,
        on_url_ready,
        cancel_event: Optional[threading.Event] = None,
    ) -> Tuple[bool, str]:
        """Inicia sesión con el flujo oficial Google OAuth 2.0 (Loopback + PKCE)."""
        try:
            tokens = self.oauth_client.authorize_in_browser(
                on_url_ready=on_url_ready,
                cancel_event=cancel_event,
            )
            payload = {
                "saved_at": datetime.now().isoformat(timespec="seconds"),
                "auth_type": "oauth2",
                "oauth": tokens,
                "cookies": [],
            }
            with self._lock:
                self._vault.save(payload)
                self._session_data = payload
                self._expired_notified = False
            summary = self.status_summary()
            self.session_changed.emit(True, summary)
            return True, summary
        except Exception as error:
            return False, str(error)

    def _get_valid_oauth_access_token(self) -> Optional[str]:
        with self._lock:
            if not self._has_oauth_tokens(self._session_data):
                return None
            oauth = dict((self._session_data or {}).get("oauth") or {})

        access_token = str(oauth.get("access_token") or "")
        refresh_token = str(oauth.get("refresh_token") or "")
        expires_at = int(oauth.get("expires_at") or 0)

        if access_token and (expires_at == 0 or time.time() < expires_at):
            return access_token

        if not refresh_token:
            return None

        refreshed = self.oauth_client.refresh_access_token(refresh_token)
        oauth["access_token"] = refreshed["access_token"]
        oauth["expires_at"] = refreshed["expires_at"]
        with self._lock:
            if self._session_data is not None:
                self._session_data["oauth"] = oauth
                self._vault.save(self._session_data)
        return oauth["access_token"]

    @staticmethod
    def detect_default_browser() -> Optional[DetectedBrowser]:
        """Devuelve el navegador predeterminado de Windows compatible con yt-dlp."""
        return WindowsDefaultBrowserDetector.detect()

    def import_from_default_browser(self) -> Tuple[bool, str]:
        """Extrae cookies de YouTube del navegador predeterminado y las guarda cifradas."""
        detected = self.detect_default_browser()
        if detected is None:
            return (
                False,
                "No se pudo detectar un navegador predeterminado compatible "
                "(Chrome, Edge, Firefox, Brave, Opera o Vivaldi).",
            )

        try:
            from yt_dlp.cookies import extract_cookies_from_browser

            jar = extract_cookies_from_browser(
                detected.ytdlp_key,
                logger=_SilentYdlLogger(),
            )
        except Exception as error:
            err_low = str(error).lower()
            if any(
                k in err_low
                for k in ("could not copy", "permission", "locked", "dpapi", "decrypt", "database")
            ):
                return (
                    False,
                    f"{detected.display_name} tiene bloqueada su base de datos de cookies "
                    "mientras está abierto. Cierra el navegador un momento y vuelve a pulsar "
                    "«Conectar sesión».",
                )
            return (
                False,
                f"No se pudieron leer las cookies de {detected.display_name}: {error}",
            )

        cookies: List[dict] = []
        for ck in jar:
            domain = str(getattr(ck, "domain", "") or "")
            if "youtube.com" not in domain.lower() and "google.com" not in domain.lower():
                continue
            name = str(getattr(ck, "name", "") or "")
            value = str(getattr(ck, "value", "") or "")
            if not name:
                continue
            expires = int(getattr(ck, "expires", 0) or 0)
            cookies.append(
                {
                    "domain": domain,
                    "path": str(getattr(ck, "path", "/") or "/"),
                    "name": name,
                    "value": value,
                    "secure": bool(getattr(ck, "secure", False)),
                    "expires": max(0, expires),
                }
            )

        if not self._has_auth_cookies(cookies):
            return (
                False,
                f"No se detectó una sesión iniciada de YouTube en {detected.display_name}. "
                "Asegúrate de haber iniciado sesión en music.youtube.com en ese navegador "
                "y vuelve a intentarlo.",
            )

        self.save_cookies(cookies, browser_name=detected.display_name)
        return True, self.status_summary()

    def save_cookies(
        self,
        cookies: List[dict],
        user_agent: str = "",
        browser_name: str = "",
    ) -> None:
        clean_cookies = [c for c in cookies if isinstance(c, dict) and c.get("name")]
        if not self._has_auth_cookies(clean_cookies):
            raise ValueError(
                "No se detectaron cookies de sesión válidas de YouTube. "
                "Completa el inicio de sesión antes de continuar."
            )
        payload = {
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "user_agent": user_agent or self.DEFAULT_USER_AGENT,
            "browser_name": browser_name,
            "cookies": clean_cookies,
        }
        with self._lock:
            self._vault.save(payload)
            self._session_data = payload
            self._expired_notified = False
        self.session_changed.emit(True, self.status_summary())

    def logout(self) -> None:
        with self._lock:
            self._vault.delete()
            self._session_data = None
            self._expired_notified = False
        self.session_changed.emit(False, "Desconectado")

    def notify_possible_expiration(self, error_text: str) -> None:
        if not self.is_authenticated():
            return
        # La sesión OAuth 2.0 se renueva automáticamente con refresh_token y no
        # depende de cookies web de yt-dlp; un video con restricción de edad
        # nunca debe marcar la cuenta de Google como caducada.
        if self.is_oauth_authenticated():
            return
        low = (error_text or "").lower()
        if "confirm your age" in low or "inappropriate for some users" in low:
            return
        if any(marker in low for marker in self.AUTH_ERROR_MARKERS):
            with self._lock:
                if self._expired_notified:
                    return
                self._expired_notified = True
            self.session_expired.emit(
                "Tu sesión de YouTube parece haber caducado. "
                "Ve a Configuración → Cuenta de YouTube para volver a iniciar sesión."
            )

    @contextmanager
    def ytdlp_cookiefile(self) -> Iterator[Optional[str]]:
        """
        Provee un archivo Netscape cookies.txt temporal solo durante la llamada
        a yt-dlp y lo elimina inmediatamente al salir del bloque.
        """
        with self._lock:
            if not self._session_data:
                yield None
                return
            cookies = list(self._session_data.get("cookies") or [])

        if not cookies:
            yield None
            return

        tmp_path = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix="meis_ck_", suffix=".txt")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write("# Netscape HTTP Cookie File\n")
                for c in cookies:
                    domain = str(c.get("domain") or ".youtube.com")
                    include_sub = "TRUE" if domain.startswith(".") else "FALSE"
                    path = str(c.get("path") or "/")
                    secure = "TRUE" if c.get("secure") else "FALSE"
                    exp = int(c.get("expires") or 0)
                    if exp < 0:
                        exp = 0
                    name = str(c.get("name") or "")
                    value = str(c.get("value") or "")
                    if not name:
                        continue
                    f.write(
                        f"{domain}\t{include_sub}\t{path}\t{secure}\t{exp}\t{name}\t{value}\n"
                    )
            yield tmp_path
        finally:
            if tmp_path and os.path.isfile(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    def _build_ytmusic_headers(self) -> Optional[Dict[str, str]]:
        with self._lock:
            if not self._session_data:
                return None
            cookies = list(self._session_data.get("cookies") or [])
            user_agent = self._session_data.get("user_agent") or self.DEFAULT_USER_AGENT

        # Conserva cookies relevantes de YouTube / Google para el encabezado Cookie.
        cookie_map: Dict[str, str] = {}
        for c in cookies:
            domain = str(c.get("domain") or "").lower()
            if "youtube.com" in domain or "google.com" in domain:
                name = str(c.get("name") or "")
                value = str(c.get("value") or "")
                if name:
                    cookie_map[name] = value

        sapisid = (
            cookie_map.get("SAPISID")
            or cookie_map.get("__Secure-3PAPISID")
            or cookie_map.get("__Secure-1PAPISID")
        )
        if not sapisid:
            return None

        origin = "https://music.youtube.com"
        ts = str(int(time.time()))
        digest = hashlib.sha1(f"{ts} {sapisid} {origin}".encode("utf-8")).hexdigest()
        cookie_header = "; ".join(f"{k}={v}" for k, v in cookie_map.items())

        return {
            "User-Agent": user_agent,
            "Accept": "*/*",
            "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
            "Content-Type": "application/json",
            "X-Goog-AuthUser": "0",
            "x-origin": origin,
            "Origin": origin,
            "Cookie": cookie_header,
            "Authorization": f"SAPISIDHASH {ts}_{digest}",
        }

    def create_ytmusic_client(self) -> YTMusic:
        """Devuelve un cliente YTMusic autenticado si hay sesión, o anónimo si no."""
        headers = self._build_ytmusic_headers()
        if headers:
            try:
                return YTMusic(auth=json.dumps(headers))
            except Exception:
                pass
        return YTMusic()

    def validate_session(self) -> Tuple[bool, str]:
        if not self.is_authenticated():
            return False, "Desconectado"
        try:
            client = self.create_ytmusic_client()
            client.get_library_playlists(limit=1)
            return True, self.status_summary()
        except Exception as error:
            self.notify_possible_expiration(str(error))
            return False, f"Sesión caducada o inválida: {error}"

    def list_user_playlists(self) -> List[dict]:
        if not self.is_authenticated():
            raise RuntimeError("Debes iniciar sesión en YouTube primero.")
        if self.is_oauth_authenticated():
            token = self._get_valid_oauth_access_token()
            if not token:
                raise RuntimeError("Tu sesión de Google caducó. Vuelve a iniciar sesión.")
            return self.oauth_client.list_playlists(token)
        client = self.create_ytmusic_client()
        raw = client.get_library_playlists(limit=100) or []
        playlists: List[dict] = []
        for item in raw:
            pl_id = item.get("playlistId")
            if not pl_id:
                continue
            thumbs = item.get("thumbnails") or []
            cover_url = thumbs[-1].get("url", "") if thumbs else ""
            playlists.append(
                {
                    "playlist_id": pl_id,
                    "title": item.get("title") or "Sin nombre",
                    "count": str(item.get("count") or ""),
                    "cover_url": cover_url,
                }
            )
        return playlists

    def fetch_and_import_playlist(self, playlist_id: str) -> dict:
        if not self.is_authenticated():
            raise RuntimeError("Debes iniciar sesión en YouTube primero.")
        if self.is_oauth_authenticated():
            token = self._get_valid_oauth_access_token()
            if not token:
                raise RuntimeError("Tu sesión de Google caducó. Vuelve a iniciar sesión.")
            details = self.oauth_client.fetch_playlist_details(token, playlist_id)
            return self.playlist_store.upsert_playlist(details)
        client = self.create_ytmusic_client()
        data = client.get_playlist(playlist_id, limit=None) or {}
        thumbs = data.get("thumbnails") or []
        cover_url = thumbs[-1].get("url", "") if thumbs else ""

        tracks: List[dict] = []
        for item in data.get("tracks") or []:
            vid = item.get("videoId")
            if not vid:
                continue
            artists = item.get("artists") or []
            artist_name = ", ".join(
                a.get("name", "") if isinstance(a, dict) else str(a)
                for a in artists
                if a
            ) or "Desconocido"
            album_obj = item.get("album") or {}
            album_name = (
                album_obj.get("name", "") if isinstance(album_obj, dict) else ""
            )
            t_thumbs = item.get("thumbnails") or []
            t_cover = t_thumbs[-1].get("url", "") if t_thumbs else cover_url
            tracks.append(
                {
                    "source_type": "streaming",
                    "ytmusic_id": vid,
                    "title": item.get("title") or "Sin título",
                    "artist": artist_name,
                    "album": album_name,
                    "duration_str": item.get("duration") or "",
                    "duration_s": int(item.get("duration_seconds") or 0),
                    "cover_url": t_cover,
                    "url": f"https://music.youtube.com/watch?v={vid}",
                }
            )

        return self.playlist_store.upsert_playlist(
            {
                "ytmusic_playlist_id": playlist_id,
                "name": data.get("title") or "Playlist de YouTube Music",
                "cover_url": cover_url,
                "tracks": tracks,
            }
        )


# Instancia compartida para toda la aplicación
youtube_auth_service = YouTubeAuthService()