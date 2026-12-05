import platform

from PySide6.QtCore import Qt, qVersion
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from Conf_idioma.idioma_manager import tr
from ui.styles import THEME_DARK


class AcercaPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(12)

        title = QLabel(tr("acerca_titulo"))
        title.setStyleSheet(
            f"font-size: 20pt; font-weight: 700; color: {THEME_DARK['accent']};"
        )
        layout.addWidget(title)

        description = QLabel(tr("acerca_descripcion"))
        description.setWordWrap(True)
        layout.addWidget(description)

        system_title = QLabel(tr("acerca_sistema_titulo"))
        system_title.setStyleSheet("font-size: 14pt; font-weight: 700;")
        layout.addWidget(system_title)

        info = QLabel(
            f"<b>OS:</b> {platform.system()} {platform.release()}<br>"
            f"<b>Python:</b> {platform.python_version()}<br>"
            f"<b>Qt:</b> {qVersion()}"
        )
        info.setTextFormat(Qt.TextFormat.RichText)
        info.setWordWrap(True)
        layout.addWidget(info)

        layout.addStretch()