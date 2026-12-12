"""Motor de reproducción sobre QMediaPlayer (reloj de audio real: position())."""

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer


class PlayerEngine(QObject):
    position_changed = Signal(int)  # ms
    duration_changed = Signal(int)  # ms
    playing_changed = Signal(bool)
    track_finished = Signal()
    error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._audio = QAudioOutput(self)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio)
        self._audio.setVolume(0.7)
        self._player.positionChanged.connect(lambda v: self.position_changed.emit(int(v)))
        self._player.durationChanged.connect(lambda v: self.duration_changed.emit(int(v)))
        self._player.playbackStateChanged.connect(self._on_state)
        self._player.mediaStatusChanged.connect(self._on_status)
        self._player.errorOccurred.connect(lambda _e, msg: self.error.emit(msg))

    # --- estado ---
    def _on_state(self, state):
        self.playing_changed.emit(state == QMediaPlayer.PlaybackState.PlayingState)

    def _on_status(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.track_finished.emit()

    @property
    def is_playing(self) -> bool:
        return self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    def position_ms(self) -> int:
        return int(self._player.position())

    def duration_ms(self) -> int:
        return int(self._player.duration())

    # --- control ---
    def load(self, path_or_url: str, autoplay: bool = True) -> None:
        url = QUrl.fromLocalFile(path_or_url) if "://" not in path_or_url else QUrl(path_or_url)
        self._player.setSource(url)
        if autoplay:
            self._player.play()

    def play(self) -> None:
        self._player.play()

    def pause(self) -> None:
        self._player.pause()

    def toggle(self) -> None:
        self.pause() if self.is_playing else self.play()

    def stop(self) -> None:
        self._player.stop()

    def release(self) -> None:
        """Detiene y suelta el archivo (evita bloqueos de archivo en Windows)."""
        self._player.stop()
        self._player.setSource(QUrl())

    def seek(self, ms: int) -> None:
        self._player.setPosition(max(0, int(ms)))

    def set_volume(self, value: float) -> None:
        self._audio.setVolume(max(0.0, min(1.0, float(value))))

    def volume(self) -> float:
        return float(self._audio.volume())

    def set_playback_rate(self, rate: float) -> None:
        self._player.setPlaybackRate(rate)
