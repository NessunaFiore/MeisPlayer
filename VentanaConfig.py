import json
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from Conf_idioma.idioma_manager import tr
from Downloader import (
    MODO_API,
    MODO_SIN_API,
    obtener_modo_spotify,
    obtener_ruta_config,
)
from ui.styles import resource_path


class ConfigApp(QDialog):
    def __init__(self, on_save_callback, on_cancel_callback=None, parent=None):
        super().__init__(parent)
        self.on_save_callback = on_save_callback
        self.on_cancel_callback = on_cancel_callback
        self._saved = False

        self.setWindowTitle(tr("config_titulo"))
        icon_path = resource_path(os.path.join("recursos", "imagenes", "Mei.ico"))
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        self.setFixedSize(500, 400)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(12)

        title = QLabel(tr("config_bienvenida"))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 16pt; font-weight: 700;")
        layout.addWidget(title)

        description = QLabel(tr("config_descripcion"))
        description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        description.setWordWrap(True)
        layout.addWidget(description)

        self.mode_combo = QComboBox()
        self.mode_combo.addItem(tr("config_modo_api"), MODO_API)
        self.mode_combo.addItem(tr("config_modo_sin_api"), MODO_SIN_API)
        self.mode_combo.setFixedHeight(32)
        try:
            current_mode = obtener_modo_spotify()
        except (OSError, ValueError):
            current_mode = MODO_API
        self.mode_combo.setCurrentIndex(
            max(0, self.mode_combo.findData(current_mode))
        )
        self.mode_combo.currentIndexChanged.connect(self._actualizar_campos_api)
        layout.addWidget(QLabel(tr("config_modo_label")))
        layout.addWidget(self.mode_combo)

        self.api_description = QLabel(tr("config_api_descripcion_api"))
        self.api_description.setWordWrap(True)
        self.api_description.setFixedHeight(44)
        layout.addWidget(self.api_description)

        form = QFormLayout()
        self.entry_id = QLineEdit()
        self.entry_secret = QLineEdit()
        self.entry_secret.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow(tr("config_client_id"), self.entry_id)
        form.addRow(tr("config_client_secret"), self.entry_secret)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        tutorial_button = QPushButton(tr("config_ver_tutorial"))
        tutorial_button.clicked.connect(self.mostrar_tutorial)
        save_button = QPushButton(tr("config_guardar"))
        save_button.clicked.connect(self.guardar_config)
        buttons.addWidget(tutorial_button)
        buttons.addWidget(save_button)
        layout.addLayout(buttons)
        self._actualizar_campos_api()
        self._centrar()

    def _actualizar_campos_api(self):
        usa_api = self.mode_combo.currentData() == MODO_API
        self.entry_id.setEnabled(usa_api)
        self.entry_secret.setEnabled(usa_api)
        self.api_description.setText(
            tr("config_api_descripcion_api")
            if usa_api
            else tr("config_api_descripcion_sin_api")
        )

    def _centrar(self):
        screen = self.screen().availableGeometry()
        self.move(
            screen.center().x() - self.width() // 2,
            screen.center().y() - self.height() // 2,
        )

    def mostrar_tutorial(self):
        tutorial = QDialog(self)
        tutorial.setWindowTitle(tr("tutorial_titulo"))
        tutorial.setWindowIcon(self.windowIcon())
        tutorial.resize(800, 600)

        layout = QVBoxLayout(tutorial)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(20, 12, 20, 12)

        modes_title = QLabel(tr("tutorial_modos_titulo"))
        modes_title.setStyleSheet("font-size: 13pt; font-weight: 700;")
        content_layout.addWidget(modes_title)
        modes_text = QLabel(tr("tutorial_modos_texto"))
        modes_text.setWordWrap(True)
        content_layout.addWidget(modes_text)

        disclaimer_title = QLabel(tr("tutorial_antes_titulo"))
        disclaimer_title.setStyleSheet("font-size: 12pt; font-weight: 700;")
        content_layout.addWidget(disclaimer_title)
        disclaimer = QLabel(tr("tutorial_antes_texto"))
        disclaimer.setWordWrap(True)
        content_layout.addWidget(disclaimer)

        pasos = [
            (
                tr("tutorial_paso1_titulo"),
                tr("tutorial_paso1_texto"),
                "tutorial_1.jpg",
            ),
            (
                tr("tutorial_paso2_titulo"),
                tr("tutorial_paso2_texto"),
                "tutorial_2.jpg",
            ),
            (
                tr("tutorial_paso3_titulo"),
                tr("tutorial_paso3_texto"),
                "tutorial_3.jpg",
            ),
        ]

        for index, (title, text, image_name) in enumerate(pasos):
            step_title = QLabel(title)
            step_title.setStyleSheet("font-size: 12pt; font-weight: 700;")
            content_layout.addWidget(step_title)
            if index == 0:
                link_label = QLabel(
                    text
                    + ' <a href="https://developer.spotify.com/dashboard">'
                    f'{tr("tutorial_paso1_link")}</a>'
                )
                link_label.setOpenExternalLinks(True)
                link_label.setWordWrap(True)
                content_layout.addWidget(link_label)
            else:
                step_text = QLabel(text)
                step_text.setWordWrap(True)
                content_layout.addWidget(step_text)

            image_path = resource_path(
                os.path.join("recursos", "imagenes", image_name)
            )
            image = QPixmap(image_path)
            if image.isNull():
                image_label = QLabel(
                    tr("tutorial_imagen_no_encontrada", nombre=image_name)
                )
                image_label.setStyleSheet("color: #E53935;")
            else:
                image_label = QLabel()
                image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                image_label.setPixmap(
                    image.scaled(
                        700,
                        300,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
            content_layout.addWidget(image_label)

        scroll.setWidget(content)
        layout.addWidget(scroll)
        close_button = QPushButton(tr("tutorial_cerrar"))
        close_button.clicked.connect(tutorial.accept)
        layout.addWidget(close_button, alignment=Qt.AlignmentFlag.AlignLeft)
        tutorial.exec()

    def guardar_config(self):
        mode = self.mode_combo.currentData()
        client_id = self.entry_id.text().strip()
        client_secret = self.entry_secret.text().strip()
        if mode == MODO_API and (not client_id or not client_secret):
            QMessageBox.warning(
                self,
                tr("config_campos_vacios_titulo"),
                tr("config_campos_vacios_msg"),
            )
            return

        try:
            config_path = obtener_ruta_config()
            config_data = {}
            if os.path.exists(config_path):
                with open(config_path, "r", encoding="utf-8") as config_file:
                    saved_config = json.load(config_file)
                if not isinstance(saved_config, dict):
                    raise ValueError("El archivo de configuración no es válido.")
                config_data.update(saved_config)

            config_data.update(
                {
                    "SPOTIFY_MODE": mode,
                }
            )
            if mode == MODO_API:
                config_data["CLIENT_ID"] = client_id
                config_data["CLIENT_SECRET"] = client_secret
            config_data.pop("API_KEYS_SETUP_PENDING", None)
            with open(config_path, "w", encoding="utf-8") as config_file:
                json.dump(config_data, config_file, indent=4)
        except (OSError, ValueError) as error:
            QMessageBox.critical(
                self,
                tr("config_error_titulo"),
                tr("config_error_guardar", error=error),
            )
            return

        self._saved = True
        QMessageBox.information(
            self,
            tr("config_guardado_titulo"),
            tr("config_guardado_msg_api")
            if mode == MODO_API
            else tr("config_guardado_msg_sin_api"),
        )
        self.on_save_callback()
        self.accept()

    def closeEvent(self, event):
        if not self._saved and self.on_cancel_callback is not None:
            self.on_cancel_callback()
        super().closeEvent(event)