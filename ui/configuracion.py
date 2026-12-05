import os

from PySide6.QtCore import QEvent, QSize, QTimer, Qt, QUrl, Signal
from PySide6.QtGui import QIcon, QMovie, QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QComboBox,
    QLabel,
    QMessageBox,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ui.styles import (
    FUENTE_MINECRAFT,
    FUENTE_WINDOWS,
    THEME_DARK,
    apply_dark_theme,
    guardar_fuente_seleccionada,
    obtener_fuente_seleccionada,
    resource_path,
)
from Downloader import MODO_API, MODO_SIN_API
from ui.theme_manager import theme_manager


class _FoxyOverlay(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("foxyOverlay")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(
            f"background-color: {THEME_DARK['background']};"
        )
        self.setGeometry(parent.rect())
        parent.installEventFilter(self)

    def eventFilter(self, watched, event):
        if (
            watched is self.parentWidget()
            and event.type() == QEvent.Type.Resize
        ):
            self.setGeometry(self.parentWidget().rect())
            movie = self.movie()
            if movie is not None:
                movie.setScaledSize(self.size())
        return super().eventFilter(watched, event)


class ConfiguracionPage(QWidget):
    cambiar_api_solicitado = Signal()
    modo_spotify_solicitado = Signal(str)

    def __init__(self, parent=None, theme_id=None, spotify_mode=MODO_API):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(12)

        title = QLabel("Configuración")
        title.setStyleSheet(
            f"font-size: 20pt; font-weight: 700; color: {THEME_DARK['accent']};"
        )
        layout.addWidget(title)

        description = QLabel(
            "El Modo con API requiere llaves y permite leer playlists completas. "
            "El Modo sin API no las necesita; admite playlists públicas de hasta "
            "100 canciones y álbumes públicos, aunque algunas carátulas pueden "
            "fallar."
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        mode_label = QLabel("Modo de lectura de Spotify:")
        layout.addWidget(mode_label)
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Modo con API", MODO_API)
        self.mode_combo.addItem("Modo sin API", MODO_SIN_API)
        self.mode_combo.setFixedHeight(32)
        self.mode_combo.setFixedWidth(320)
        self.set_spotify_mode(spotify_mode)
        layout.addWidget(self.mode_combo)

        self.font_combo = None
        if theme_id in ("tema1", "tema2"):
            layout.addWidget(QLabel("Fuente de la aplicación:"))
            self.font_combo = QComboBox()
            self.font_combo.addItem("Segoe UI", FUENTE_WINDOWS)
            self.font_combo.addItem("Minecraft", FUENTE_MINECRAFT)
            self.font_combo.setFixedHeight(32)
            self.font_combo.setFixedWidth(320)
            self._fuente_guardada = obtener_fuente_seleccionada()
            self.font_combo.setCurrentIndex(
                self.font_combo.findData(self._fuente_guardada)
            )
            self.font_combo.currentIndexChanged.connect(self._cambiar_fuente)
            layout.addWidget(self.font_combo)

        apply_mode_button = QPushButton("Aplicar modo")
        apply_mode_button.clicked.connect(self._solicitar_cambio_modo)
        layout.addWidget(apply_mode_button, alignment=Qt.AlignmentFlag.AlignLeft)

        change_api_button = QPushButton("Cambiar API Keys")
        change_api_button.clicked.connect(self.cambiar_api_solicitado.emit)
        layout.addWidget(change_api_button, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch()
        self.egg_button = None
        if theme_id in ("tema1", "tema2"):
            self._add_egg_button(layout)

    def set_spotify_mode(self, mode):
        index = self.mode_combo.findData(mode)
        if index >= 0:
            self.mode_combo.setCurrentIndex(index)

    def _solicitar_cambio_modo(self):
        self.modo_spotify_solicitado.emit(self.mode_combo.currentData())

    def _cambiar_fuente(self):
        if self.font_combo is None:
            return

        fuente = self.font_combo.currentData()
        try:
            guardar_fuente_seleccionada(fuente)
            app = QApplication.instance()
            if app is not None:
                apply_dark_theme(app, theme_manager.current_theme_id)
        except (OSError, ValueError) as error:
            QMessageBox.warning(
                self,
                "No se pudo cambiar la fuente",
                str(error),
            )
            self.font_combo.blockSignals(True)
            self.font_combo.setCurrentIndex(
                self.font_combo.findData(self._fuente_guardada)
            )
            self.font_combo.blockSignals(False)
            return

        self._fuente_guardada = fuente

    def _add_egg_button(self, layout):
        bottom_row = QHBoxLayout()
        self.egg_button = QToolButton(self)
        self.egg_button.setObjectName("eggButton")
        self.egg_button.setFixedSize(30, 30)
        self.egg_button.setAutoRaise(True)
        self.egg_button.setToolTip("Huevo de Pascua")
        self.egg_button.setAccessibleName("Huevo de Pascua")

        egg_path = resource_path(
            os.path.join("recursos", "Egg", "Egg.png")
        )
        if os.path.isfile(egg_path):
            icon_pixmap = QPixmap(egg_path)
            if icon_pixmap.isNull():
                print(f"No se pudo cargar el icono del huevo: {egg_path}")
                self.egg_button.setText("E")
            else:
                self.egg_button.setIcon(QIcon(icon_pixmap))
                self.egg_button.setIconSize(QSize(24, 24))
        else:
            self.egg_button.setText("E")

        bottom_row.addWidget(
            self.egg_button,
            alignment=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom,
        )
        bottom_row.addStretch()
        layout.addLayout(bottom_row)

        self._egg_click_count = 0
        self._egg_click_timer = QTimer(self)
        self._egg_click_timer.setSingleShot(True)
        self._egg_click_timer.setInterval(2000)
        self._egg_click_timer.timeout.connect(self._reset_egg_counter)
        self.egg_button.clicked.connect(self._register_egg_click)
        self._foxy_movie = None
        self._foxy_overlay = None
        self._foxy_last_frame_seen = False
        self._audio_output = None
        self._media_player = None

    def _reset_egg_counter(self):
        self._egg_click_count = 0

    def _register_egg_click(self):
        self._egg_click_count += 1
        self._egg_click_timer.start()
        if self._egg_click_count > 10:
            self._reset_egg_counter()
            self._egg_click_timer.stop()
            self._show_foxy()

    def _show_foxy(self):
        egg_directory = os.path.join("recursos", "Egg")
        gif_path = resource_path(os.path.join(egg_directory, "foxy.gif"))
        audio_path = resource_path(os.path.join(egg_directory, "Foxy.mp3"))
        missing_resources = [
            path for path in (gif_path, audio_path) if not os.path.isfile(path)
        ]
        if missing_resources:
            missing_names = ", ".join(
                os.path.basename(path) for path in missing_resources
            )
            QMessageBox.information(
                self,
                "Huevo de Pascua",
                f"Aún faltan estos recursos: {missing_names}.",
            )
            return

        movie = QMovie(gif_path)
        if not movie.isValid():
            QMessageBox.critical(
                self,
                "Huevo de Pascua",
                f"No se pudo cargar la animación: {gif_path}",
            )
            return
        movie.jumpToFrame(0)

        if self._foxy_movie is not None:
            self._foxy_movie.stop()
        if self._media_player is not None:
            self._media_player.stop()

        overlay = self._foxy_overlay
        if overlay is None:
            overlay = _FoxyOverlay(self.window())
            overlay.setAccessibleName("Animación de Foxy")
            self._foxy_overlay = overlay
        overlay.setGeometry(overlay.parentWidget().rect())
        movie.setScaledSize(overlay.size())
        self._foxy_movie = movie
        self._foxy_last_frame_seen = False
        overlay.setMovie(movie)

        if self._media_player is None:
            self._audio_output = QAudioOutput(self)
            self._media_player = QMediaPlayer(self)
            self._media_player.setAudioOutput(self._audio_output)
            self._media_player.errorOccurred.connect(
                self._audio_playback_error
            )
        self._media_player.setSource(QUrl.fromLocalFile(audio_path))
        movie.frameChanged.connect(self._foxy_frame_changed)
        movie.started.connect(self._media_player.play)
        movie.finished.connect(self._finish_foxy)
        overlay.show()
        overlay.raise_()
        movie.start()

    def _foxy_frame_changed(self, frame_number):
        movie = self._foxy_movie
        if movie is None:
            return
        if frame_number == movie.frameCount() - 1:
            self._foxy_last_frame_seen = True
        elif frame_number == 0 and self._foxy_last_frame_seen:
            self._finish_foxy()

    def _finish_foxy(self):
        if self._foxy_movie is not None:
            self._foxy_movie.stop()
        if self._foxy_overlay is not None:
            self._foxy_overlay.hide()
        if self._media_player is not None:
            self._media_player.stop()
        self._foxy_last_frame_seen = False

    def _audio_playback_error(self, error, message):
        QMessageBox.warning(
            self,
            "Error de audio",
            f"No se pudo reproducir Foxy.mp3 ({error}):\n{message}",
        )
