"""Cliente POO de Google OAuth 2.0 (Loopback + PKCE) y YouTube Data API v3.

Permite autenticar la cuenta de YouTube del usuario directamente mediante la
pantalla oficial de permisos de Google en el navegador predeterminado, sin
tocar las bases de cookies cifradas de Chrome/Edge.
"""

from __future__ import annotations

import base64
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
import secrets
import sys
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple
import urllib.error
import urllib.parse
import urllib.request

_DEFAULT_AUTH_URI = "https://accounts.google.com/o/oauth2/v2/auth"
_DEFAULT_TOKEN_URI = "https://oauth2.googleapis.com/token"
_YOUTUBE_SCOPE = "https://www.googleapis.com/auth/youtube.readonly"
_YT_API_BASE = "https://www.googleapis.com/youtube/v3"

_SUCCESS_HTML = """<!doctype html>
<html lang="es"><head><meta charset="utf-8"><title>Mei's Player</title>
<style>
  body { font-family: 'Segoe UI', sans-serif; background: #160c18; color: #f5f5f5;
         display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; }
  .card { background: #241628; border: 1px solid #4a3052; border-radius: 14px;
          padding: 30px 36px; max-width: 420px; text-align: center; }
  h1 { color: #e879b9; font-size: 20px; margin: 0 0 10px; }
  p { color: #c7bcd1; font-size: 14px; margin: 0; line-height: 1.5; }
</style></head>
<body><div class="card">
  <h1>Cuenta conectada</h1>
  <p>Tu cuenta de YouTube se vinculó correctamente con Mei's Player.<br>Ya puedes cerrar esta pestaña.</p>
</div></body></html>"""

_ERROR_HTML = """<!doctype html>
<html lang="es"><head><meta charset="utf-8"><title>Mei's Player</title>
<style>
  body { font-family: 'Segoe UI', sans-serif; background: #160c18; color: #f5f5f5;
         display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; }
  .card { background: #241628; border: 1px solid #6b2a3e; border-radius: 14px;
          padding: 30px 36px; max-width: 420px; text-align: center; }
  h1 { color: #e55353; font-size: 20px; margin: 0 0 10px; }
  p { color: #c7bcd1; font-size: 14px; margin: 0; line-height: 1.5; }
</style></head>
<body><div class="card">
  <h1>Autorización cancelada</h1>
  <p>No se completó el inicio de sesión. Puedes cerrar esta pestaña e intentarlo de nuevo.</p>
</div></body></html>"""


def find_google_oauth_config_path() -> Optional[str]:
    """Busca recursos/NO TOCAR/google_oauth.json en desarrollo o empaquetado PyInstaller."""
    rel = os.path.join("recursos", "NO TOCAR", "google_oauth.json")
    candidates: List[str] = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", "")
        if meipass:
            candidates.append(os.path.join(meipass, rel))
        candidates.append(os.path.join(os.path.dirname(sys.executable), rel))
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    candidates.append(os.path.join(root, rel))
    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


class GoogleOAuthClient:
    """Gestiona el flujo OAuth 2.0 (Loopback + PKCE) y llamadas a YouTube Data API v3."""

    def __init__(self, config_path: Optional[str] = None) -> None:
        self._config_path = config_path or find_google_oauth_config_path()

    def is_configured(self) -> bool:
        return self._load_client_config() is not None

    def _load_client_config(self) -> Optional[dict]:
        path = self._config_path or find_google_oauth_config_path()
        if not path or not os.path.isfile(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            cfg = raw.get("installed") or raw.get("web") or raw
            if not isinstance(cfg, dict):
                return None
            if not cfg.get("client_id") or not cfg.get("client_secret"):
                return None
            return {
                "client_id": str(cfg["client_id"]),
                "client_secret": str(cfg["client_secret"]),
                "auth_uri": str(cfg.get("auth_uri") or _DEFAULT_AUTH_URI),
                "token_uri": str(cfg.get("token_uri") or _DEFAULT_TOKEN_URI),
            }
        except (OSError, ValueError):
            return None

    @staticmethod
    def _generate_pkce() -> Tuple[str, str]:
        verifier = secrets.token_urlsafe(64)[:96]
        digest = hashlib.sha256(verifier.encode("ascii")).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
        return verifier, challenge

    def authorize_in_browser(
        self,
        on_url_ready: Callable[[str], None],
        cancel_event: Optional[threading.Event] = None,
        timeout_s: float = 180.0,
    ) -> dict:
        """Ejecuta OAuth 2.0 con servidor loopback en 127.0.0.1 y devuelve los tokens."""
        cfg = self._load_client_config()
        if cfg is None:
            raise RuntimeError(
                "No se encontró la configuración OAuth de Google "
                "(recursos/NO TOCAR/google_oauth.json)."
            )

        verifier, challenge = self._generate_pkce()
        state = secrets.token_urlsafe(24)
        result: Dict[str, Optional[str]] = {"code": None, "error": None}

        class _CallbackHandler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                parsed = urllib.parse.urlparse(self.path)
                if parsed.path != "/callback":
                    self.send_response(404)
                    self.end_headers()
                    return
                qs = urllib.parse.parse_qs(parsed.query)
                got_state = (qs.get("state") or [""])[0]
                got_error = (qs.get("error") or [""])[0]
                got_code = (qs.get("code") or [""])[0]

                if got_error:
                    result["error"] = got_error
                    html = _ERROR_HTML
                elif got_state != state or not got_code:
                    result["error"] = "invalid_state"
                    html = _ERROR_HTML
                else:
                    result["code"] = got_code
                    html = _SUCCESS_HTML

                body = html.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args) -> None:  # noqa: A002
                pass

        server = HTTPServer(("127.0.0.1", 0), _CallbackHandler)
        server.timeout = 0.35
        port = server.server_address[1]
        redirect_uri = f"http://127.0.0.1:{port}/callback"

        params = urllib.parse.urlencode(
            {
                "client_id": cfg["client_id"],
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": _YOUTUBE_SCOPE,
                "access_type": "offline",
                "prompt": "consent",
                "state": state,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            }
        )
        auth_url = f"{cfg['auth_uri']}?{params}"
        on_url_ready(auth_url)

        deadline = time.monotonic() + timeout_s
        try:
            while result["code"] is None and result["error"] is None:
                if cancel_event is not None and cancel_event.is_set():
                    raise RuntimeError("Inicio de sesión cancelado por el usuario.")
                if time.monotonic() >= deadline:
                    raise RuntimeError(
                        "Tiempo de espera agotado. Vuelve a pulsar «Iniciar sesión con Google»."
                    )
                server.handle_request()
        finally:
            server.server_close()

        if result["error"]:
            raise RuntimeError(f"Google canceló o rechazó la autorización ({result['error']}).")

        token_data = self._post_form(
            cfg["token_uri"],
            {
                "code": result["code"] or "",
                "client_id": cfg["client_id"],
                "client_secret": cfg["client_secret"],
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
                "code_verifier": verifier,
            },
        )
        access_token = str(token_data.get("access_token") or "")
        if not access_token:
            raise RuntimeError("Google no devolvió un token de acceso válido.")

        expires_in = int(token_data.get("expires_in") or 3600)
        channel_name = self.fetch_channel_name(access_token)
        return {
            "access_token": access_token,
            "refresh_token": str(token_data.get("refresh_token") or ""),
            "expires_at": int(time.time()) + max(60, expires_in - 60),
            "channel_name": channel_name,
        }

    def refresh_access_token(self, refresh_token: str) -> dict:
        cfg = self._load_client_config()
        if cfg is None or not refresh_token:
            raise RuntimeError("No hay refresh_token disponible para renovar la sesión.")
        token_data = self._post_form(
            cfg["token_uri"],
            {
                "client_id": cfg["client_id"],
                "client_secret": cfg["client_secret"],
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
        access_token = str(token_data.get("access_token") or "")
        if not access_token:
            raise RuntimeError("No se pudo renovar el token de acceso de Google.")
        expires_in = int(token_data.get("expires_in") or 3600)
        return {
            "access_token": access_token,
            "expires_at": int(time.time()) + max(60, expires_in - 60),
        }

    def fetch_channel_name(self, access_token: str) -> str:
        try:
            data = self._api_get(
                f"{_YT_API_BASE}/channels?part=snippet&mine=true",
                access_token,
            )
            items = data.get("items") or []
            if items:
                return str(items[0].get("snippet", {}).get("title") or "")
        except Exception:
            pass
        return ""

    def list_playlists(self, access_token: str) -> List[dict]:
        playlists: List[dict] = []
        page_token = ""
        for _ in range(10):
            qs = {
                "part": "snippet,contentDetails",
                "mine": "true",
                "maxResults": "50",
            }
            if page_token:
                qs["pageToken"] = page_token
            url = f"{_YT_API_BASE}/playlists?{urllib.parse.urlencode(qs)}"
            data = self._api_get(url, access_token)
            for item in data.get("items") or []:
                pl_id = str(item.get("id") or "")
                if not pl_id:
                    continue
                snippet = item.get("snippet") or {}
                details = item.get("contentDetails") or {}
                cover_url = self._best_thumbnail(snippet.get("thumbnails") or {})
                playlists.append(
                    {
                        "playlist_id": pl_id,
                        "title": str(snippet.get("title") or "Sin nombre"),
                        "count": str(details.get("itemCount") or "0"),
                        "cover_url": cover_url,
                    }
                )
            page_token = str(data.get("nextPageToken") or "")
            if not page_token:
                break
        return playlists

    def fetch_playlist_details(self, access_token: str, playlist_id: str) -> dict:
        meta_qs = urllib.parse.urlencode({"part": "snippet", "id": playlist_id})
        meta = self._api_get(f"{_YT_API_BASE}/playlists?{meta_qs}", access_token)
        meta_items = meta.get("items") or []
        pl_snippet = meta_items[0].get("snippet", {}) if meta_items else {}
        pl_title = str(pl_snippet.get("title") or "Playlist de YouTube")
        pl_cover = self._best_thumbnail(pl_snippet.get("thumbnails") or {})

        tracks: List[dict] = []
        page_token = ""
        for _ in range(20):
            qs = {
                "part": "snippet,contentDetails",
                "playlistId": playlist_id,
                "maxResults": "50",
            }
            if page_token:
                qs["pageToken"] = page_token
            url = f"{_YT_API_BASE}/playlistItems?{urllib.parse.urlencode(qs)}"
            data = self._api_get(url, access_token)
            for item in data.get("items") or []:
                snippet = item.get("snippet") or {}
                details = item.get("contentDetails") or {}
                vid = str(
                    details.get("videoId")
                    or (snippet.get("resourceId") or {}).get("videoId")
                    or ""
                )
                if not vid:
                    continue
                title = str(snippet.get("title") or "Sin título")
                if title in ("Deleted video", "Private video"):
                    continue
                artist = str(
                    snippet.get("videoOwnerChannelTitle")
                    or snippet.get("channelTitle")
                    or "Desconocido"
                ).replace(" - Topic", "")
                t_cover = self._best_thumbnail(snippet.get("thumbnails") or {}) or pl_cover
                tracks.append(
                    {
                        "source_type": "streaming",
                        "ytmusic_id": vid,
                        "title": title,
                        "artist": artist,
                        "album": pl_title,
                        "duration_str": "",
                        "duration_s": 0,
                        "cover_url": t_cover,
                        "url": f"https://music.youtube.com/watch?v={vid}",
                    }
                )
            page_token = str(data.get("nextPageToken") or "")
            if not page_token:
                break

        return {
            "ytmusic_playlist_id": playlist_id,
            "name": pl_title,
            "cover_url": pl_cover,
            "tracks": tracks,
        }

    @staticmethod
    def _best_thumbnail(thumbs: dict) -> str:
        for key in ("maxres", "standard", "high", "medium", "default"):
            entry = thumbs.get(key)
            if isinstance(entry, dict) and entry.get("url"):
                return str(entry["url"])
        return ""

    @staticmethod
    def _post_form(url: str, fields: Dict[str, str]) -> dict:
        data = urllib.parse.urlencode(fields).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            body = err.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Error OAuth HTTP {err.code}: {body[:200]}") from err

    @staticmethod
    def _api_get(url: str, access_token: str) -> dict:
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            body = err.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"YouTube API HTTP {err.code}: {body[:200]}") from err
