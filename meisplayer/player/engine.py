"""Motor de reproducción sobre QMediaPlayer con reconexión automática de audio."""

from typing import Optional

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtMultimedia import QAudioDevice, QAudioOutput, QMediaDevices, QMediaPlayer

from meisplayer.player.audio_device_monitor import AudioDeviceMonitor


class PlayerEngine(QObject):
    position_changed = Signal(int)  # ms
    duration_changed = Signal(int)  # ms
    playing_changed = Signal(bool)
    track_finished = Signal()
    error = Signal(str)
    audio_device_changed = Signal(str)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._volume: float = 0.7
        self._muted: bool = False
        self._playback_rate: float = 1.0

        # Estado para reconexión transparente ante cambio de dispositivo.
        self._reconnecting: bool = False
        self._last_known_pos_ms: int = 0
        self._pos_at_switch_ms: int = 0
        self._pending_restore_pos_ms: Optional[int] = None
        self._pending_restore_play: bool = False
        self._desired_playing: bool = False

        default_device = QMediaDevices.defaultAudioOutput()
        self._audio = self._create_audio_output(default_device)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio)

        self._player.positionChanged.connect(self._on_position)
        self._player.durationChanged.connect(self._on_duration)
        self._player.playbackStateChanged.connect(self._on_state)
        self._player.mediaStatusChanged.connect(self._on_status)
        self._player.errorOccurred.connect(self._on_error)

        self._reconnect_safety_timer = QTimer(self)
        self._reconnect_safety_timer.setSingleShot(True)
        self._reconnect_safety_timer.setInterval(2500)
        self._reconnect_safety_timer.timeout.connect(self._finish_reconnecting)

        self._verify_timer = QTimer(self)
        self._verify_timer.setSingleShot(True)
        self._verify_timer.setInterval(450)
        self._verify_timer.timeout.connect(self._verify_after_device_switch)

        self._device_monitor = AudioDeviceMonitor(self)
        self._device_monitor.default_device_changed.connect(
            self._on_default_device_changed
        )

    def _create_audio_output(self, device: Optional[QAudioDevice]) -> QAudioOutput:
        if device is not None and not device.isNull():
            audio = QAudioOutput(device, self)
        else:
            audio = QAudioOutput(self)
        audio.setVolume(self._volume)
        audio.setMuted(self._muted)
        return audio

    # --- señales internas ---
    def _on_position(self, value: int) -> None:
        pos = max(0, int(value))
        if self._reconnecting and pos == 0 and self._last_known_pos_ms > 0:
            return
        self._last_known_pos_ms = pos
        self.position_changed.emit(pos)

    def _on_duration(self, value: int) -> None:
        self.duration_changed.emit(max(0, int(value)))

    def _on_state(self, state: QMediaPlayer.PlaybackState) -> None:
        if self._reconnecting:
            return
        self.playing_changed.emit(state == QMediaPlayer.PlaybackState.PlayingState)

    def _on_status(self, status: QMediaPlayer.MediaStatus) -> None:
        if self._reconnecting:
            if status in (
                QMediaPlayer.MediaStatus.LoadedMedia,
                QMediaPlayer.MediaStatus.BufferedMedia,
            ):
                self._apply_pending_restore()
            return

        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._desired_playing = False
            self.track_finished.emit()

    def _on_error(self, _err, msg: str) -> None:
        if self._reconnecting:
            return
        # Si ocurre un error de salida justo al desconectar audífonos,
        # comprobamos inmediatamente si cambió el dispositivo por defecto.
        self._device_monitor.force_check()
        if not self._reconnecting:
            self.error.emit(msg)

    # --- reconexión ante cambio de dispositivo de audio ---
    def _on_default_device_changed(self, new_device: QAudioDevice) -> None:
        source = self._player.source()
        current_state = self._player.playbackState()
        was_playing = (
            current_state == QMediaPlayer.PlaybackState.PlayingState
            or self._desired_playing
        )
        was_paused = current_state == QMediaPlayer.PlaybackState.PausedState
        saved_pos = max(int(self._player.position()), self._last_known_pos_ms)

        self._reconnecting = True
        self._reconnect_safety_timer.start()

        old_audio = self._audio
        self._audio = self._create_audio_output(new_device)
        self._player.setAudioOutput(self._audio)
        if old_audio is not None:
            old_audio.deleteLater()

        device_name = (
            new_device.description()
            if (new_device is not None and not new_device.isNull())
            else ""
        )
        self.audio_device_changed.emit(device_name)

        if source.isEmpty() or (not was_playing and not was_paused):
            self._finish_reconnecting()
            return

        # Si no hay ningún dispositivo de salida temporalmente, conservamos
        # el estado deseado para reanudar en cuanto vuelva a existir uno.
        if new_device is None or new_device.isNull():
            self._pending_restore_pos_ms = saved_pos
            self._pending_restore_play = was_playing
            self._player.pause()
            self._finish_reconnecting()
            return

        self._pending_restore_pos_ms = saved_pos
        self._pending_restore_play = was_playing
        self._pos_at_switch_ms = saved_pos

        if (
            self._player.playbackState() == QMediaPlayer.PlaybackState.StoppedState
            or self._player.error() != QMediaPlayer.Error.NoError
        ):
            self._reload_source_for_restore(source)
        else:
            # En Windows (WASAPI/FFmpeg), pausar brevemente, aplicar el nuevo
            # QAudioOutput, hacer seek y reanudar evita que el sink quede mudo.
            self._player.pause()
            self._player.setPlaybackRate(self._playback_rate)
            self._player.setPosition(saved_pos)
            if was_playing:
                self._player.play()
            self._verify_timer.start()

    def _reload_source_for_restore(self, source: QUrl) -> None:
        self._player.stop()
        self._player.setSource(QUrl())
        self._player.setSource(source)

    def _apply_pending_restore(self) -> None:
        target_pos = self._pending_restore_pos_ms
        should_play = self._pending_restore_play
        self._pending_restore_pos_ms = None
        self._pending_restore_play = False

        self._player.setPlaybackRate(self._playback_rate)
        if target_pos is not None and target_pos > 0:
            self._player.setPosition(target_pos)
        if should_play:
            self._player.play()
        else:
            self._player.pause()

        self._finish_reconnecting()

    def _verify_after_device_switch(self) -> None:
        if not self._reconnecting:
            return
        source = self._player.source()
        stalled = (
            self._pending_restore_play
            and int(self._player.position()) == self._pos_at_switch_ms
            and self.duration_ms() > self._pos_at_switch_ms + 500
        )
        if (
            self._pending_restore_play
            and not source.isEmpty()
            and (
                self._player.playbackState() != QMediaPlayer.PlaybackState.PlayingState
                or stalled
            )
        ):
            self._reload_source_for_restore(source)
            return
        self._pending_restore_pos_ms = None
        self._pending_restore_play = False
        self._finish_reconnecting()

    def _finish_reconnecting(self) -> None:
        if not self._reconnecting:
            return
        self._reconnect_safety_timer.stop()
        self._verify_timer.stop()
        self._reconnecting = False
        self.playing_changed.emit(self.is_playing)

    # --- estado ---
    @property
    def is_playing(self) -> bool:
        return self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    def position_ms(self) -> int:
        return int(self._player.position())

    def duration_ms(self) -> int:
        return int(self._player.duration())

    # --- control ---
    def load(self, path_or_url: str, autoplay: bool = True) -> None:
        self._reconnecting = False
        self._pending_restore_pos_ms = None
        self._pending_restore_play = False
        self._last_known_pos_ms = 0
        self._desired_playing = bool(autoplay)

        url = (
            QUrl.fromLocalFile(path_or_url)
            if "://" not in path_or_url
            else QUrl(path_or_url)
        )
        self._player.setSource(url)
        self._player.setPlaybackRate(self._playback_rate)
        if autoplay:
            self._player.play()

    def play(self) -> None:
        self._desired_playing = True
        self._player.play()

    def pause(self) -> None:
        self._desired_playing = False
        self._player.pause()

    def toggle(self) -> None:
        self.pause() if self.is_playing else self.play()

    def stop(self) -> None:
        self._desired_playing = False
        self._last_known_pos_ms = 0
        self._player.stop()

    def release(self) -> None:
        """Detiene y suelta el archivo (evita bloqueos de archivo en Windows)."""
        self._desired_playing = False
        self._reconnecting = False
        self._pending_restore_pos_ms = None
        self._pending_restore_play = False
        self._last_known_pos_ms = 0
        self._reconnect_safety_timer.stop()
        self._verify_timer.stop()
        self._player.stop()
        self._player.setSource(QUrl())

    def shutdown(self) -> None:
        """Detiene el monitor de dispositivos y libera el reproductor."""
        self._device_monitor.stop()
        self.release()

    def seek(self, ms: int) -> None:
        target = max(0, int(ms))
        self._last_known_pos_ms = target
        self._player.setPosition(target)

    def set_volume(self, value: float) -> None:
        self._volume = max(0.0, min(1.0, float(value)))
        self._audio.setVolume(self._volume)

    def volume(self) -> float:
        return float(self._audio.volume())

    def set_playback_rate(self, rate: float) -> None:
        self._playback_rate = float(rate)
        self._player.setPlaybackRate(self._playback_rate)