"""Monitor de dispositivos de salida de audio por defecto (Windows / Qt6)."""

from typing import Optional

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtMultimedia import QAudioDevice, QMediaDevices


class AudioDeviceMonitor(QObject):
    """
    Detecta cambios en el dispositivo de salida predeterminado del sistema
    (conexión/desconexión de audífonos por cable, USB, Bluetooth o cambio
    manual del dispositivo predeterminado en Windows).
    """

    default_device_changed = Signal(object)  # QAudioDevice

    DEBOUNCE_MS = 150
    POLL_INTERVAL_MS = 800

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._media_devices = QMediaDevices(self)
        self._current_device: QAudioDevice = QMediaDevices.defaultAudioOutput()
        self._current_device_id: bytes = self._extract_id(self._current_device)
        self._current_device_desc: str = self.current_device_name()

        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(self.DEBOUNCE_MS)
        self._debounce_timer.timeout.connect(self._evaluate_default_device)

        # Respaldo ligero para cambios de dispositivo predeterminado en Windows
        # que algunos drivers no notifican mediante audioOutputsChanged.
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(self.POLL_INTERVAL_MS)
        self._poll_timer.timeout.connect(self._evaluate_default_device)

        self._media_devices.audioOutputsChanged.connect(self._schedule_check)
        self._poll_timer.start()

    @staticmethod
    def _extract_id(device: Optional[QAudioDevice]) -> bytes:
        if device is None or device.isNull():
            return b""
        return bytes(device.id())

    @property
    def current_device(self) -> QAudioDevice:
        return self._current_device

    def current_device_name(self) -> str:
        if self._current_device is None or self._current_device.isNull():
            return ""
        return self._current_device.description()

    def stop(self) -> None:
        """Detiene los temporizadores del monitor antes de cerrar la app."""
        self._debounce_timer.stop()
        self._poll_timer.stop()

    def force_check(self) -> None:
        """Fuerza una comprobación inmediata del dispositivo predeterminado."""
        self._evaluate_default_device()

    def _schedule_check(self) -> None:
        self._debounce_timer.start()

    def _evaluate_default_device(self) -> None:
        new_device = QMediaDevices.defaultAudioOutput()
        new_id = self._extract_id(new_device)
        new_desc = new_device.description() if (new_device is not None and not new_device.isNull()) else ""

        available_ids = {
            self._extract_id(dev) for dev in QMediaDevices.audioOutputs()
        }
        previous_missing = bool(
            self._current_device_id and self._current_device_id not in available_ids
        )

        if (
            new_id != self._current_device_id
            or new_desc != self._current_device_desc
            or previous_missing
        ):
            self._current_device = new_device
            self._current_device_id = new_id
            self._current_device_desc = new_desc
            self.default_device_changed.emit(new_device)