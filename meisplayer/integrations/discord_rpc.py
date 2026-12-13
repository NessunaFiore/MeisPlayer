"""Discord Rich Presence (F4 / H6) sobre IPC local de Windows (cero dependencias externas).

- Usa activity type=2 (Listening -> "Escuchando Mei's Player").
- Client ID cargado desde MEIS_DISCORD_CLIENT_ID, ajustes o recursos/NO TOCAR/discord.json
  (nunca hardcodeado en el código).
- Reconexión automática en segundo plano si Discord no está abierto.
- Limpia el estado tras pausa prolongada (5 min) o al cerrar la app.
"""

import ctypes
import json
import logging
import os
import struct
import sys
import threading
import time
import uuid
from ctypes import wintypes
from typing import Dict, Optional, Tuple

from PySide6.QtCore import QObject, QTimer, Qt, Signal

log = logging.getLogger("meisplayer")

_ACTIVITY_LISTENING = 2
_PAUSE_CLEAR_MS = 5 * 60 * 1000
_RECONNECT_INTERVAL_S = 15.0


def _clip(text: str, limit: int = 128) -> str:
    t = (text or "").strip()
    if not t:
        return ""
    if len(t) == 1:
        t = t + " "
    return t[: limit - 1] + "…" if len(t) > limit else t


def load_discord_config(store=None) -> Tuple[str, str]:
    """Devuelve (client_id, large_image_fallback) sin hardcodear secretos."""
    env_id = os.environ.get("MEIS_DISCORD_CLIENT_ID", "").strip()
    if env_id:
        return env_id, "mei_logo"

    if store is not None:
        cfg_id = str(store.get("discord_client_id", "") or "").strip()
        if cfg_id:
            return cfg_id, "mei_logo"

    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(os.path.join(os.path.dirname(sys.executable), "recursos", "NO TOCAR", "discord.json"))
        meipass = getattr(sys, "_MEIPASS", "")
        if meipass:
            candidates.append(os.path.join(meipass, "recursos", "NO TOCAR", "discord.json"))
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    candidates.append(os.path.join(root, "recursos", "NO TOCAR", "discord.json"))

    for path in candidates:
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                cid = str(data.get("client_id", "") or "").strip()
                fb = str(data.get("large_image_fallback", "mei_logo") or "mei_logo").strip()
                if cid:
                    return cid, fb
            except (OSError, ValueError):
                pass
    return "", "mei_logo"


def format_activity(
    title: str,
    artist: str = "",
    album: str = "",
    duration_s: float = 0.0,
    position_s: float = 0.0,
    playing: bool = True,
    cover_url: Optional[str] = None,
    fallback_asset: str = "mei_logo",
    hide_title: bool = False,
    show_lyrics: bool = False,
    lyric_line: str = "",
    now: Optional[float] = None,
) -> Dict:
    """Construye el payload de actividad para Discord SET_ACTIVITY (puro, testeable)."""
    now_ts = time.time() if now is None else float(now)

    if hide_title:
        activity: Dict = {
            "type": _ACTIVITY_LISTENING,
            "details": "Escuchando música",
            "state": "Mei's Player",
            "assets": {
                "large_image": fallback_asset or "mei_logo",
                "large_text": "Mei's Player",
            },
        }
    else:
        details = _clip(title) or "Mei's Player"
        if show_lyrics and lyric_line and lyric_line.strip():
            state = _clip(lyric_line)
        else:
            state = _clip(artist) or "Mei's Player"
            if not playing and state:
                state = _clip(f"{state} · En pausa")

        activity = {
            "type": _ACTIVITY_LISTENING,
            "details": details,
            "state": state,
            "assets": {
                "large_image": cover_url or fallback_asset or "mei_logo",
                "large_text": _clip(album) or "Mei's Player",
            },
        }

    if playing and duration_s > 0:
        pos = max(0.0, min(float(position_s), float(duration_s)))
        start = int(now_ts - pos)
        end = int(start + float(duration_s))
        activity["timestamps"] = {"start": start, "end": end}

    return activity


class _CoverUrlCache:
    """Resuelve URL pública de carátula vía iTunes Search API (sin cuenta)."""

    def __init__(self):
        self._cache: Dict[Tuple[str, str], Optional[str]] = {}
        self._lock = threading.Lock()

    def get_cached(self, artist: str, title: str) -> Tuple[bool, Optional[str]]:
        key = ((artist or "").strip().casefold(), (title or "").strip().casefold())
        with self._lock:
            if key in self._cache:
                return True, self._cache[key]
        return False, None

    def resolve(self, artist: str, title: str, album: str = "") -> Optional[str]:
        hit, val = self.get_cached(artist, title)
        if hit:
            return val
        key = ((artist or "").strip().casefold(), (title or "").strip().casefold())
        url: Optional[str] = None
        if title and title.strip():
            try:
                import requests

                term = f"{artist} {title}".strip() if artist else title.strip()
                resp = requests.get(
                    "https://itunes.apple.com/search",
                    params={"term": term, "media": "music", "limit": 1},
                    timeout=4.0,
                )
                if resp.status_code == 200:
                    results = resp.json().get("results") or []
                    if results:
                        art = results[0].get("artworkUrl100", "")
                        if art.startswith("https://"):
                            url = art.replace("100x100bb", "512x512bb")
            except Exception:
                url = None
        with self._lock:
            if len(self._cache) > 500:
                self._cache.clear()
            self._cache[key] = url
        return url


class DiscordIpcClient:
    """Cliente IPC local de Windows (named pipe \\\\.\\pipe\\discord-ipc-N)."""

    def __init__(self, client_id: str):
        self.client_id = client_id
        self._handle = None

    @property
    def connected(self) -> bool:
        return self._handle is not None

    def connect(self) -> bool:
        if self._handle is not None:
            return True
        if sys.platform != "win32" or not self.client_id:
            return False

        kernel32 = ctypes.windll.kernel32
        GENERIC_READ_WRITE = 0x80000000 | 0x40000000
        OPEN_EXISTING = 3
        INVALID_HANDLE = wintypes.HANDLE(-1).value

        for i in range(10):
            pipe_name = f"\\\\.\\pipe\\discord-ipc-{i}"
            handle = kernel32.CreateFileW(
                pipe_name, GENERIC_READ_WRITE, 0, None, OPEN_EXISTING, 0, None
            )
            if handle and handle != INVALID_HANDLE:
                self._handle = handle
                try:
                    self._send(0, {"v": 1, "client_id": self.client_id})
                    self._recv()
                    return True
                except OSError:
                    self.close()
        return False

    def _send(self, opcode: int, payload: Dict) -> None:
        if self._handle is None:
            raise OSError("IPC no conectado")
        data = json.dumps(payload).encode("utf-8")
        frame = struct.pack("<II", opcode, len(data)) + data
        written = wintypes.DWORD(0)
        ok = ctypes.windll.kernel32.WriteFile(
            self._handle, frame, len(frame), ctypes.byref(written), None
        )
        if not ok:
            raise OSError("Error escribiendo en pipe de Discord")

    def _recv(self) -> Tuple[int, Dict]:
        if self._handle is None:
            raise OSError("IPC no conectado")
        kernel32 = ctypes.windll.kernel32
        header = ctypes.create_string_buffer(8)
        read = wintypes.DWORD(0)
        if not kernel32.ReadFile(self._handle, header, 8, ctypes.byref(read), None) or read.value < 8:
            raise OSError("Error leyendo cabecera IPC")
        op, length = struct.unpack("<II", header.raw)
        if length <= 0 or length > 1024 * 1024:
            return op, {}
        buf = ctypes.create_string_buffer(length)
        if not kernel32.ReadFile(self._handle, buf, length, ctypes.byref(read), None):
            raise OSError("Error leyendo cuerpo IPC")
        try:
            return op, json.loads(buf.raw[: read.value].decode("utf-8"))
        except ValueError:
            return op, {}

    def set_activity(self, activity: Optional[Dict]) -> bool:
        if not self.connect():
            return False
        payload = {
            "cmd": "SET_ACTIVITY",
            "args": {"pid": os.getpid(), "activity": activity},
            "nonce": str(uuid.uuid4()),
        }
        try:
            self._send(1, payload)
            self._recv()
            return True
        except OSError:
            self.close()
            return False

    def close(self) -> None:
        if self._handle is not None:
            try:
                ctypes.windll.kernel32.CloseHandle(self._handle)
            except Exception:
                pass
            self._handle = None


class DiscordPresenceService(QObject):
    """Gestiona Rich Presence en segundo plano con degradación elegante."""

    _cover_ready = Signal(str, str)  # cache_key, url

    def __init__(self, store=None, parent=None):
        super().__init__(parent)
        self._store = store
        self._client_id, self._fallback = load_discord_config(store)
        self._ipc = DiscordIpcClient(self._client_id)
        self._covers = _CoverUrlCache()
        self._lock = threading.Lock()
        self._last_reconnect_try = 0.0

        self._enabled = bool(store.get("discord_enabled", True)) if store is not None else True
        self._hide_title = bool(store.get("discord_hide_title", False)) if store is not None else False
        self._show_lyrics = bool(store.get("discord_show_lyrics", False)) if store is not None else False

        self._title = ""
        self._artist = ""
        self._album = ""
        self._duration_s = 0.0
        self._position_s = 0.0
        self._playing = False
        self._lyric_line = ""
        self._cover_url: Optional[str] = None

        self._pause_timer = QTimer(self)
        self._pause_timer.setSingleShot(True)
        self._pause_timer.setInterval(_PAUSE_CLEAR_MS)
        self._pause_timer.timeout.connect(self.clear)

        self._retry_timer = QTimer(self)
        self._retry_timer.setInterval(int(_RECONNECT_INTERVAL_S * 1000))
        self._retry_timer.timeout.connect(self._retry_if_needed)
        self._retry_timer.start()

        self._cover_ready.connect(self._on_cover_resolved, Qt.ConnectionType.QueuedConnection)

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def hide_title(self) -> bool:
        return self._hide_title

    @property
    def show_lyrics(self) -> bool:
        return self._show_lyrics

    def set_enabled(self, val: bool) -> None:
        self._enabled = bool(val)
        if self._store is not None:
            self._store.set("discord_enabled", self._enabled)
        if not self._enabled:
            self.clear()
        elif self._title:
            self._push_async()

    def set_hide_title(self, val: bool) -> None:
        self._hide_title = bool(val)
        if self._store is not None:
            self._store.set("discord_hide_title", self._hide_title)
        if self._enabled and self._title:
            self._push_async()

    def set_show_lyrics(self, val: bool) -> None:
        self._show_lyrics = bool(val)
        if self._store is not None:
            self._store.set("discord_show_lyrics", self._show_lyrics)
        if self._enabled and self._title:
            self._push_async()

    def update_track(
        self,
        title: str,
        artist: str = "",
        album: str = "",
        duration_s: float = 0.0,
        position_s: float = 0.0,
        playing: bool = True,
    ) -> None:
        self._title = title
        self._artist = artist
        self._album = album
        self._duration_s = duration_s
        self._position_s = position_s
        self._playing = playing
        self._lyric_line = ""

        hit, url = self._covers.get_cached(artist, title)
        self._cover_url = url if hit else None
        if not hit and title and not self._hide_title:
            threading.Thread(
                target=self._resolve_cover_worker,
                args=(artist, title, album),
                daemon=True,
            ).start()

        self._update_pause_timer()
        if self._enabled and self._title:
            self._push_async()

    def update_playback(self, playing: bool, position_s: float) -> None:
        self._playing = playing
        self._position_s = position_s
        self._update_pause_timer()
        if self._enabled and self._title:
            self._push_async()

    def update_lyric_line(self, line: str) -> None:
        if not self._show_lyrics or line == self._lyric_line:
            return
        self._lyric_line = line
        if self._enabled and self._title and self._playing:
            self._push_async()

    def _update_pause_timer(self) -> None:
        if self._playing or not self._title:
            self._pause_timer.stop()
        else:
            self._pause_timer.start()

    def _resolve_cover_worker(self, artist: str, title: str, album: str) -> None:
        url = self._covers.resolve(artist, title, album)
        if url:
            self._cover_ready.emit(f"{artist}|{title}", url)

    def _on_cover_resolved(self, key: str, url: str) -> None:
        if key == f"{self._artist}|{self._title}":
            self._cover_url = url
            if self._enabled and self._title:
                self._push_async()

    def _retry_if_needed(self) -> None:
        if self._enabled and self._title and not self._ipc.connected:
            self._push_async()

    def _push_async(self) -> None:
        if not self._client_id:
            return
        activity = format_activity(
            title=self._title,
            artist=self._artist,
            album=self._album,
            duration_s=self._duration_s,
            position_s=self._position_s,
            playing=self._playing,
            cover_url=self._cover_url,
            fallback_asset=self._fallback,
            hide_title=self._hide_title,
            show_lyrics=self._show_lyrics,
            lyric_line=self._lyric_line,
        )
        threading.Thread(target=self._send_worker, args=(activity,), daemon=True).start()

    def _send_worker(self, activity: Optional[Dict]) -> None:
        with self._lock:
            now = time.monotonic()
            if not self._ipc.connected and (now - self._last_reconnect_try) < 5.0:
                return
            self._last_reconnect_try = now
            self._ipc.set_activity(activity)

    def clear(self) -> None:
        if not self._client_id or not self._ipc.connected:
            return
        threading.Thread(target=self._send_worker, args=(None,), daemon=True).start()

    def shutdown(self) -> None:
        self._pause_timer.stop()
        self._retry_timer.stop()
        with self._lock:
            if self._ipc.connected:
                self._ipc.set_activity(None)
                self._ipc.close()
