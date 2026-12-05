import os

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from Conf_idioma.idioma_manager import tr
from ui.styles import THEME_DARK, resource_path


class ApoyarPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)

        title = QLabel(tr("apoyar_titulo"))
        title.setStyleSheet(
            f"font-size: 20pt; font-weight: 700; color: {THEME_DARK['accent']};"
        )
        layout.addWidget(title)

        message = QLabel(tr("apoyar_mensaje"))
        message.setWordWrap(True)
        layout.addWidget(message)

        logo_path = resource_path(
            os.path.join("recursos", "kofi", "kofi_logo.png")
        )
        logo = QPixmap(logo_path)
        if logo.isNull():
            raise OSError(f"No se pudo cargar el logo de Ko-fi: {logo_path}")

        self.kofi_button = QPushButton()
        self.kofi_button.setIcon(QIcon(logo))
        self.kofi_button.setIconSize(QSize(215, 58))
        self.kofi_button.setFixedSize(225, 68)
        self.kofi_button.setAccessibleName(tr("apoyar_kofi_tooltip"))
        self.kofi_button.setToolTip(tr("apoyar_kofi_tooltip"))
        self.kofi_button.setStyleSheet(
            f"""
            QPushButton {{
                background-color: transparent;
                border: none;
                padding: 0;
            }}
            QPushButton:hover {{
                background-color: {THEME_DARK['hover']};
                border-radius: 6px;
            }}
            """
        )
        self.kofi_button.clicked.connect(self.abrir_kofi)
        layout.addWidget(
            self.kofi_button,
            alignment=Qt.AlignmentFlag.AlignLeft,
        )

        contacto_label = QLabel(
            tr("apoyar_contacto", color=THEME_DARK["accent"])
        )
        contacto_label.setWordWrap(True)
        contacto_label.setStyleSheet("margin-top: 20px; font-size: 11pt;")
        layout.addWidget(contacto_label)

        layout.addStretch()

    def abrir_kofi(self):
        QDesktopServices.openUrl(QUrl("https://ko-fi.com/xannystar"))