"""Garantía de instancia única usando IPC nativo de Qt + Mutex de Windows (Hito 1)."""

import ctypes
import sys
import time
from typing import Optional

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket


class SingleInstanceGuard(QObject):
    """Garantiza una única instancia de la aplicación y enfoca la existente."""

    second_instance_detected = Signal()

    DEFAULT_SERVER_NAME = "MeisPlayer_SingleInstance_IPC_v1"
    MUTEX_NAME = "Local\\MeisPlayer_SingleInstance_Mutex_v1"
    ACTIVATE_MESSAGE = b"ACTIVATE"

    def __init__(
        self,
        server_name: str = DEFAULT_SERVER_NAME,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._server_name = server_name
        self._server: Optional[QLocalServer] = None
        self._mutex_handle: Optional[int] = None

    def acquire(
        self,
        wait_for_restart: bool = False,
        restart_timeout_s: float = 3.0,
    ) -> bool:
        """
        Intenta tomar el bloqueo de instancia única.
        - Si ya existe una instancia viva, le envía ACTIVATE y retorna False.
        - Si wait_for_restart es True, espera brevemente a que la anterior cierre.
        """
        if wait_for_restart:
            deadline = time.monotonic() + restart_timeout_s
            while time.monotonic() < deadline:
                if not self._ping_existing_instance(notify=False):
                    break
                time.sleep(0.1)

        if self._ping_existing_instance(notify=True):
            return False

        if not self._acquire_win32_mutex():
            # Otra instancia tiene el mutex; intentamos notificarla por socket.
            self._ping_existing_instance(notify=True)
            return False

        QLocalServer.removeServer(self._server_name)

        server = QLocalServer(self)
        server.newConnection.connect(self._handle_new_connection)
        if not server.listen(self._server_name):
            if self._ping_existing_instance(notify=True):
                self._release_win32_mutex()
                return False
            QLocalServer.removeServer(self._server_name)
            if not server.listen(self._server_name):
                self._release_win32_mutex()
                return False

        self._server = server
        return True

    def release(self) -> None:
        """Libera el servidor local y el mutex antes de cerrar."""
        if self._server is not None:
            try:
                self._server.close()
            finally:
                self._server.deleteLater()
                self._server = None
            QLocalServer.removeServer(self._server_name)
        self._release_win32_mutex()

    def _acquire_win32_mutex(self) -> bool:
        if sys.platform != "win32":
            return True
        try:
            kernel32 = ctypes.windll.kernel32
            ERROR_ALREADY_EXISTS = 183
            handle = kernel32.CreateMutexW(None, False, self.MUTEX_NAME)
            if not handle:
                return True
            if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
                kernel32.CloseHandle(handle)
                return False
            self._mutex_handle = handle
            return True
        except Exception:
            return True

    def _release_win32_mutex(self) -> None:
        if sys.platform == "win32" and self._mutex_handle:
            try:
                ctypes.windll.kernel32.CloseHandle(self._mutex_handle)
            except Exception:
                pass
            self._mutex_handle = None

    def _ping_existing_instance(self, notify: bool) -> bool:
        socket = QLocalSocket()
        socket.connectToServer(self._server_name)
        if not socket.waitForConnected(250):
            socket.abort()
            return False

        if notify:
            socket.write(self.ACTIVATE_MESSAGE)
            socket.flush()
            socket.waitForBytesWritten(250)

        socket.disconnectFromServer()
        socket.close()
        return True

    def _handle_new_connection(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            client = self._server.nextPendingConnection()
            if client is None:
                continue
            client.waitForReadyRead(150)
            payload = bytes(client.readAll())
            client.disconnectFromServer()
            client.deleteLater()
            if not payload or self.ACTIVATE_MESSAGE in payload:
                self.second_instance_detected.emit()
