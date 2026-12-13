"""Integración nativa de Windows (solo Windows, sin dependencias externas):
1. Botones de vista previa en barra de tareas (ITaskbarList3: Anterior, Play/Pausa, Siguiente).
2. Teclas multimedia y botones de audífonos Bluetooth (WM_APPCOMMAND + RegisterHotKey).
"""

import ctypes
import logging
import sys
from ctypes import POINTER, Structure, byref, c_int, c_uint32, c_void_p, cast
from ctypes import wintypes
from typing import Callable, Optional

from PySide6.QtCore import QAbstractNativeEventFilter, QObject

from meisplayer.ui.icons import make_player_icon
from meisplayer.ui.strings import t

log = logging.getLogger("meisplayer")

_WM_COMMAND = 0x0111
_WM_HOTKEY = 0x0312
_WM_APPCOMMAND = 0x0319
_THBN_CLICKED = 0x1800

_THB_ICON = 0x0002
_THB_TOOLTIP = 0x0004
_THB_FLAGS = 0x0008
_THBF_ENABLED = 0x0000

_ID_PREV = 101
_ID_PLAY = 102
_ID_NEXT = 103

_APPCOMMAND_NEXT = 11
_APPCOMMAND_PREV = 12
_APPCOMMAND_STOP = 13
_APPCOMMAND_PLAY_PAUSE = 14
_APPCOMMAND_PLAY = 46
_APPCOMMAND_PAUSE = 47

_HOTKEYS = {
    9001: (0xB3, "play_pause"),  # VK_MEDIA_PLAY_PAUSE
    9002: (0xB0, "next"),        # VK_MEDIA_NEXT_TRACK
    9003: (0xB1, "prev"),        # VK_MEDIA_PREV_TRACK
    9004: (0xB2, "stop"),        # VK_MEDIA_STOP
}


class _GUID(Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", wintypes.BYTE * 8),
    ]


def _guid(d1, d2, d3, d4_hex):
    return _GUID(d1, d2, d3, (wintypes.BYTE * 8)(*bytes.fromhex(d4_hex)))


_CLSID_TASKBAR_LIST = _guid(0x56FDF344, 0xFD6D, 0x11D0, "958A006097C9A090")
_IID_ITASKBAR_LIST3 = _guid(0xEA1AFB91, 0x9E28, 0x4B86, "90E99E9F8A5EEFAF")


class _THUMBBUTTON(Structure):
    _fields_ = [
        ("dwMask", wintypes.DWORD),
        ("iId", wintypes.UINT),
        ("iBitmap", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 260),
        ("dwFlags", wintypes.DWORD),
    ]


class _MSG(Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt", wintypes.POINT),
    ]


def _qicon_to_hicon(icon_name: str) -> Optional[int]:
    icon = make_player_icon(icon_name, "#ffffff", 20)
    img = icon.pixmap(20, 20).toImage()
    if img.isNull():
        return None
    return int(img.toHICON())


class WindowsMediaBridge(QObject):
    """Conecta botones de vista previa de barra de tareas y teclas de audífonos."""

    def __init__(
        self,
        window,
        on_play_pause: Callable[[], None],
        on_prev: Callable[[], None],
        on_next: Callable[[], None],
        on_stop: Optional[Callable[[], None]] = None,
        on_play: Optional[Callable[[], None]] = None,
        on_pause: Optional[Callable[[], None]] = None,
    ):
        super().__init__(window)
        self._window = window
        self._on_play_pause = on_play_pause
        self._on_prev = on_prev
        self._on_next = on_next
        self._on_stop = on_stop or on_play_pause
        self._on_play = on_play or on_play_pause
        self._on_pause = on_pause or on_play_pause

        self._taskbar_ptr = c_void_p()
        self._buttons_added = False
        self._playing = False
        self._msg_tb_created = 0
        self._cached_hwnd = 0
        self._hotkeys_ok = []
        self._filter = None

        if sys.platform != "win32":
            return

        try:
            user32 = ctypes.windll.user32
            self._msg_tb_created = user32.RegisterWindowMessageW("TaskbarButtonCreated")
        except Exception:
            log.exception("No se pudo inicializar WindowsMediaBridge")

    def _hwnd(self) -> int:
        return self._cached_hwnd

    def _register_hotkeys(self) -> None:
        hwnd = self._hwnd()
        if not hwnd:
            return
        user32 = ctypes.windll.user32
        for hk_id, (vk, _) in _HOTKEYS.items():
            if user32.RegisterHotKey(hwnd, hk_id, 0, vk):
                self._hotkeys_ok.append(hk_id)

    def ensure_taskbar_buttons(self) -> None:
        if sys.platform != "win32" or not self._window.isVisible():
            return
        if not self._cached_hwnd:
            try:
                self._cached_hwnd = int(self._window.winId())
            except Exception:
                return
        if self._filter is None:
            from PySide6.QtWidgets import QApplication

            app = QApplication.instance()
            if app is not None:
                self._filter = _NativeFilter(self)
                app.installNativeEventFilter(self._filter)
        if not self._hotkeys_ok:
            self._register_hotkeys()
        if self._buttons_added:
            return
        hwnd = self._hwnd()
        if not hwnd:
            return
        try:
            ole32 = ctypes.windll.ole32
            ole32.CoInitialize(None)
            if not self._taskbar_ptr:
                hr = ole32.CoCreateInstance(
                    byref(_CLSID_TASKBAR_LIST),
                    None,
                    1,  # CLSCTX_INPROC_SERVER
                    byref(_IID_ITASKBAR_LIST3),
                    byref(self._taskbar_ptr),
                )
                if hr != 0 or not self._taskbar_ptr:
                    return
                # vtable[3] = HrInit
                self._call_vtable(3, ctypes.HRESULT)

            buttons = (_THUMBBUTTON * 3)()
            specs = [
                (_ID_PREV, "prev", t("prev")),
                (_ID_PLAY, "pause" if self._playing else "play",
                 t("pause") if self._playing else t("play")),
                (_ID_NEXT, "next", t("next")),
            ]
            icons = []
            for i, (bid, iname, tip) in enumerate(specs):
                hicon = _qicon_to_hicon(iname)
                if hicon:
                    icons.append(hicon)
                buttons[i].dwMask = _THB_ICON | _THB_TOOLTIP | _THB_FLAGS
                buttons[i].iId = bid
                buttons[i].hIcon = hicon or 0
                buttons[i].szTip = tip[:259]
                buttons[i].dwFlags = _THBF_ENABLED

            # vtable[15] = ThumbBarAddButtons(hwnd, cButtons, pButton)
            hr = self._call_vtable(
                15, ctypes.HRESULT,
                wintypes.HWND, wintypes.UINT, POINTER(_THUMBBUTTON),
                hwnd, 3, buttons,
            )
            for hicon in icons:
                ctypes.windll.user32.DestroyIcon(hicon)
            if hr == 0:
                self._buttons_added = True
        except Exception:
            log.debug("ThumbBarAddButtons no disponible", exc_info=True)

    def set_playing(self, playing: bool) -> None:
        self._playing = playing
        if sys.platform != "win32" or not self._buttons_added or not self._taskbar_ptr:
            return
        hwnd = self._hwnd()
        if not hwnd:
            return
        try:
            btn = _THUMBBUTTON()
            btn.dwMask = _THB_ICON | _THB_TOOLTIP
            btn.iId = _ID_PLAY
            hicon = _qicon_to_hicon("pause" if playing else "play")
            btn.hIcon = hicon or 0
            btn.szTip = (t("pause") if playing else t("play"))[:259]
            # vtable[16] = ThumbBarUpdateButtons(hwnd, cButtons, pButton)
            self._call_vtable(
                16, ctypes.HRESULT,
                wintypes.HWND, wintypes.UINT, POINTER(_THUMBBUTTON),
                hwnd, 1, byref(btn),
            )
            if hicon:
                ctypes.windll.user32.DestroyIcon(hicon)
        except Exception:
            pass

    def _call_vtable(self, index: int, restype, *argtypes_and_args):
        half = len(argtypes_and_args) // 2
        argtypes = argtypes_and_args[:half]
        args = argtypes_and_args[half:]
        vtable = cast(self._taskbar_ptr, POINTER(POINTER(c_void_p)))[0]
        proto = ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)
        fn = proto(vtable[index])
        return fn(self._taskbar_ptr, *args)

    def handle_native(self, msg_ptr: int) -> bool:
        try:
            msg = _MSG.from_address(msg_ptr)
            if msg.hwnd != self._hwnd():
                # WM_HOTKEY puede llegar al hilo o al hwnd
                if msg.message != _WM_HOTKEY:
                    return False

            if self._msg_tb_created and msg.message == self._msg_tb_created:
                self._buttons_added = False
                self.ensure_taskbar_buttons()
                return False

            if msg.message == _WM_COMMAND:
                hi = (msg.wParam >> 16) & 0xFFFF
                lo = msg.wParam & 0xFFFF
                if hi == _THBN_CLICKED:
                    if lo == _ID_PREV:
                        self._on_prev()
                        return True
                    if lo == _ID_PLAY:
                        self._on_play_pause()
                        return True
                    if lo == _ID_NEXT:
                        self._on_next()
                        return True

            if msg.message == _WM_HOTKEY:
                entry = _HOTKEYS.get(int(msg.wParam))
                if entry:
                    action = entry[1]
                    if action == "play_pause":
                        self._on_play_pause()
                    elif action == "next":
                        self._on_next()
                    elif action == "prev":
                        self._on_prev()
                    elif action == "stop":
                        self._on_stop()
                    return True

            if msg.message == _WM_APPCOMMAND:
                cmd = (msg.lParam >> 16) & 0x0FFF
                if cmd == _APPCOMMAND_PLAY_PAUSE:
                    self._on_play_pause()
                    return True
                if cmd == _APPCOMMAND_NEXT:
                    self._on_next()
                    return True
                if cmd == _APPCOMMAND_PREV:
                    self._on_prev()
                    return True
                if cmd == _APPCOMMAND_STOP:
                    self._on_stop()
                    return True
                if cmd == _APPCOMMAND_PLAY:
                    self._on_play()
                    return True
                if cmd == _APPCOMMAND_PAUSE:
                    self._on_pause()
                    return True
        except Exception:
            pass
        return False

    def shutdown(self) -> None:
        if sys.platform != "win32":
            return
        try:
            hwnd = self._hwnd()
            if hwnd:
                for hk_id in self._hotkeys_ok:
                    ctypes.windll.user32.UnregisterHotKey(hwnd, hk_id)
            self._hotkeys_ok.clear()
            if self._filter is not None:
                from PySide6.QtWidgets import QApplication

                app = QApplication.instance()
                if app is not None:
                    app.removeNativeEventFilter(self._filter)
                self._filter = None
            if self._taskbar_ptr:
                # vtable[2] = Release
                self._call_vtable(2, c_uint32)
                self._taskbar_ptr = c_void_p()
        except Exception:
            pass


class _NativeFilter(QAbstractNativeEventFilter):
    def __init__(self, bridge: WindowsMediaBridge):
        super().__init__()
        self._bridge = bridge

    def nativeEventFilter(self, event_type, message):
        if event_type in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            if self._bridge.handle_native(int(message)):
                return True, 0
        return False, 0
