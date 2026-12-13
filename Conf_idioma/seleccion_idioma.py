import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from ui.styles import resource_path
from .idioma_manager import guardar_idioma


class SeleccionIdioma(QDialog):
    """
    Ventana no bloqueante que se muestra antes de ConfigApp
    para que el usuario elija idioma en el primer arranque.
    """

    def __init__(self, on_seleccion_callback=None, parent=None):
        super().__init__(parent)
        self.on_seleccion_callback = on_seleccion_callback
        self._codigo_elegido = None

        self.setWindowTitle("Mei's Player")
        icon_path = resource_path(os.path.join("recursos", "imagenes", "Mei.ico"))
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        self.setFixedSize(520, 320)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 26, 30, 26)
        layout.setSpacing(16)

        self.title = QLabel("Selecciona tu idioma / Select your language")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setStyleSheet("font-size: 16pt; font-weight: 700;")
        layout.addWidget(self.title)

        self.description = QLabel(
            "Elige el idioma con el que quieres usar Mei's Player.\n"
            "Choose the language you want to use Mei's Player in."
        )
        self.description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.description.setWordWrap(True)
        layout.addWidget(self.description)

        # Usamos un GridLayout para 2 filas de 2 columnas
        botones_layout = QGridLayout()
        botones_layout.setSpacing(14)

        self.btn_esp = QPushButton("Español")
        self.btn_esp.setFixedHeight(46)
        self.btn_esp.setStyleSheet("font-size: 12pt; font-weight: 600;")
        self.btn_esp.clicked.connect(lambda: self._elegir("esp"))

        self.btn_eng = QPushButton("English")
        self.btn_eng.setFixedHeight(46)
        self.btn_eng.setStyleSheet("font-size: 12pt; font-weight: 600;")
        self.btn_eng.clicked.connect(lambda: self._elegir("eng"))

        self.btn_prt = QPushButton("Português")
        self.btn_prt.setFixedHeight(46)
        self.btn_prt.setStyleSheet("font-size: 12pt; font-weight: 600;")
        self.btn_prt.clicked.connect(lambda: self._elegir("prt"))

        self.btn_itl = QPushButton("Italiano")
        self.btn_itl.setFixedHeight(46)
        self.btn_itl.setStyleSheet("font-size: 12pt; font-weight: 600;")
        self.btn_itl.clicked.connect(lambda: self._elegir("itl"))

        botones_layout.addWidget(self.btn_esp, 0, 0)
        botones_layout.addWidget(self.btn_eng, 0, 1)
        botones_layout.addWidget(self.btn_prt, 1, 0)
        botones_layout.addWidget(self.btn_itl, 1, 1)

        layout.addLayout(botones_layout)

        self._centrar()

    def _centrar(self):
        pantalla = self.screen().availableGeometry() if self.screen() else None
        if pantalla is None:
            return
        self.move(
            pantalla.center().x() - self.width() // 2,
            pantalla.center().y() - self.height() // 2,
        )

    def _elegir(self, codigo):
        try:
            guardar_idioma(codigo)
        except (OSError, ValueError) as error:
            print(f"No se pudo guardar el idioma: {error}")
            return
        self._codigo_elegido = codigo
        if self.on_seleccion_callback is not None:
            self.on_seleccion_callback(codigo)
        self.accept()

    def codigo_elegido(self):
        return self._codigo_elegido