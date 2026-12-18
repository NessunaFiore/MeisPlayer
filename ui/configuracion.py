import os
import platform

from PySide6.QtCore import QEvent, QSize, QTimer, Qt, QUrl, Signal, qVersion
from PySide6.QtGui import QDesktopServices, QFont, QIcon, QMovie, QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from meisplayer.ui.widgets.safe_controls import SafeComboBox as QComboBox

from Conf_idioma.idioma_manager import obtener_idioma, tr
from Downloader import MODO_API, MODO_SIN_API
from meisplayer.ui.theme.palette import live_theme_bus
from ui.styles import (
    FUENTE_MINECRAFT,
    FUENTE_WINDOWS,
    THEME_DARK,
    apply_dark_theme,
    guardar_fuente_seleccionada,
    obtener_fuente_seleccionada,
    resource_path,
)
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
    idioma_solicitado = Signal(str)

    def __init__(self, parent=None, theme_id=None, spotify_mode=MODO_API):
        super().__init__(parent)

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}")

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(12)
        self.content_layout = layout

        self._title_label = QLabel(tr("configuracion_titulo"))
        layout.addWidget(self._title_label)

        description = QLabel(tr("configuracion_descripcion"))
        description.setWordWrap(True)
        layout.addWidget(description)

        # Contenedor reservado para interruptores del sistema e integraciones
        self.toggles_container = QWidget(content)
        self.toggles_container.setStyleSheet("background: transparent;")
        self.toggles_layout = QVBoxLayout(self.toggles_container)
        self.toggles_layout.setContentsMargins(0, 4, 0, 4)
        self.toggles_layout.setSpacing(10)
        layout.addWidget(self.toggles_container)

        language_label = QLabel(tr("configuracion_idioma_label"))
        layout.addWidget(language_label)
        self.language_combo = QComboBox()
        self.language_combo.addItem(tr("configuracion_idioma_esp"), "esp")
        self.language_combo.addItem(tr("configuracion_idioma_eng"), "eng")
        self.language_combo.addItem(tr("configuracion_idioma_prt"), "prt")
        self.language_combo.addItem(tr("configuracion_idioma_itl"), "itl")
        self.language_combo.setFixedHeight(32)
        self.language_combo.setFixedWidth(320)
        current_lang = obtener_idioma()
        idx = self.language_combo.findData(current_lang)
        if idx >= 0:
            self.language_combo.setCurrentIndex(idx)
        self.language_combo.currentIndexChanged.connect(self._solicitar_cambio_idioma)
        layout.addWidget(self.language_combo)

        mode_label = QLabel(tr("configuracion_modo_label"))
        layout.addWidget(mode_label)
        self.mode_combo = QComboBox()
        self.mode_combo.addItem(tr("config_modo_api"), MODO_API)
        self.mode_combo.addItem(tr("config_modo_sin_api"), MODO_SIN_API)
        self.mode_combo.setFixedHeight(32)
        self.mode_combo.setFixedWidth(320)
        self.set_spotify_mode(spotify_mode)
        layout.addWidget(self.mode_combo)

        is_standard_layout = theme_manager.current_theme.layout != "vinyl"
        self.font_combo = None
        if is_standard_layout:
            layout.addWidget(QLabel(tr("configuracion_fuente_label")))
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

        apply_mode_button = QPushButton(tr("configuracion_aplicar_modo"))
        apply_mode_button.clicked.connect(self._solicitar_cambio_modo)
        layout.addWidget(apply_mode_button, alignment=Qt.AlignmentFlag.AlignLeft)

        change_api_button = QPushButton(tr("configuracion_cambiar_api"))
        change_api_button.clicked.connect(self.cambiar_api_solicitado.emit)
        layout.addWidget(change_api_button, alignment=Qt.AlignmentFlag.AlignLeft)

        # Sección "Acerca de" al final de Configuración
        self._add_about_section(layout)

        layout.addStretch()
        self.egg_button = None
        if is_standard_layout:
            self._add_egg_button(layout)

        scroll.setWidget(content)
        outer_layout.addWidget(scroll)

        self._refresh_theme_styles()
        live_theme_bus.theme_changed.connect(self._refresh_theme_styles)

    def _add_about_section(self, layout: QVBoxLayout) -> None:
        self._about_separator = QFrame()
        self._about_separator.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(self._about_separator)

        self._about_title = QLabel(tr("acerca_titulo"))
        layout.addWidget(self._about_title)

        about_description = QLabel(tr("acerca_descripcion"))
        about_description.setWordWrap(True)
        layout.addWidget(about_description)

        system_title = QLabel(tr("acerca_sistema_titulo"))
        system_title.setStyleSheet("font-size: 12pt; font-weight: 700; background: transparent;")
        layout.addWidget(system_title)

        system_info = QLabel(
            f"<b>OS:</b> {platform.system()} {platform.release()}<br>"
            f"<b>Python:</b> {platform.python_version()}<br>"
            f"<b>Qt:</b> {qVersion()}"
        )
        system_info.setTextFormat(Qt.TextFormat.RichText)
        system_info.setWordWrap(True)
        layout.addWidget(system_info)

    def _refresh_theme_styles(self, _theme_id: str = "") -> None:
        self._title_label.setStyleSheet(
            f"font-size: 20pt; font-weight: 700; color: {THEME_DARK['accent']}; background: transparent;"
        )
        self._about_separator.setStyleSheet(
            f"color: {THEME_DARK['outline']}; margin-top: 14px;"
        )
        self._about_title.setStyleSheet(
            f"font-size: 16pt; font-weight: 700; color: {THEME_DARK['accent']}; background: transparent;"
        )

    def add_integration_widget(self, widget: QWidget) -> None:
        """Inserta un ajuste/interruptor en el bloque de integraciones."""
        self.toggles_layout.addWidget(widget)

    def set_spotify_mode(self, mode):
        index = self.mode_combo.findData(mode)
        if index >= 0:
            self.mode_combo.setCurrentIndex(index)

    def _solicitar_cambio_modo(self):
        self.modo_spotify_solicitado.emit(self.mode_combo.currentData())

    def _solicitar_cambio_idioma(self):
        codigo = self.language_combo.currentData()
        if codigo != obtener_idioma():
            self.idioma_solicitado.emit(codigo)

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
                tr("configuracion_error_fuente_titulo"),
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
        self.egg_button.setToolTip(tr("configuracion_egg_tooltip"))
        self.egg_button.setAccessibleName(tr("configuracion_egg_tooltip"))

        egg_path = resource_path(
            os.path.join("recursos", "Egg", "Egg.png")
        )
        if os.path.isfile(egg_path):
            icon_pixmap = QPixmap(egg_path)
            if icon_pixmap.isNull():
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
                tr("configuracion_egg_info_titulo"),
                tr("configuracion_egg_faltan", nombres=missing_names),
            )
            return

        movie = QMovie(gif_path)
        if not movie.isValid():
            QMessageBox.critical(
                self,
                tr("configuracion_egg_info_titulo"),
                tr("configuracion_egg_error_anim", ruta=gif_path),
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
            tr("configuracion_error_audio_titulo"),
            tr("configuracion_error_audio_msg", error=error, mensaje=message),
        )