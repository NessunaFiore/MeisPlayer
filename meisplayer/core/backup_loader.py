import json
import os
import threading

from PySide6.QtCore import QObject, Signal


class BackgroundBackupLoader(QObject):
    """Carga el archivo de backup (ultima_busqueda.json) en segundo plano."""

    loaded = Signal(list)
    failed = Signal(str)
    empty = Signal()

    def __init__(self, backup_path: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._backup_path = backup_path
        self._cancelled = threading.Event()
        self._worker: threading.Thread | None = None

    def start(self) -> None:
        """Inicia la lectura en un hilo daemon sin bloquear la interfaz."""
        self._cancelled.clear()
        self._worker = threading.Thread(
            target=self._run,
            name="backup-loader",
            daemon=True,
        )
        self._worker.start()

    def cancel(self) -> None:
        """Marca la carga como cancelada para ignorar resultados tardíos."""
        self._cancelled.set()

    def _run(self) -> None:
        if self._cancelled.is_set():
            return

        if not os.path.exists(self._backup_path):
            self.empty.emit()
            return

        try:
            with open(self._backup_path, "r", encoding="utf-8") as cache_file:
                songs = json.load(cache_file)
            if not isinstance(songs, list):
                raise ValueError("El archivo de backup no contiene una lista válida.")
        except (OSError, ValueError) as error:
            if not self._cancelled.is_set():
                self.failed.emit(str(error))
            return

        if not self._cancelled.is_set():
            self.loaded.emit(songs)