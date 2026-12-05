import os

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from ui.styles import THEME_DARK, resource_path


class ApoyarPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)

        title = QLabel("Apoya Mei's Player")
        title.setStyleSheet(
            f"font-size: 20pt; font-weight: 700; color: {THEME_DARK['accent']};"
        )
        layout.addWidget(title)

        message = QLabel(
            "Si te gusta la app y quieres invitarme un café, ¡puedes hacerlo aquí! "
            "Cada propina me ayuda a seguir mejorando. ¡Muah lov u!"
        )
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
        self.kofi_button.setAccessibleName("Apóyame en Ko-fi")
        self.kofi_button.setToolTip("Apóyame en Ko-fi")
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

        # --- NUEVO: Texto de contacto de Discord ---
        # Usamos HTML para poder poner el nombre de usuario en negrita y con color
        contacto_label = QLabel(
            "Si tienes sugerencias, dudas o inconvenientes, puedes contactarme en "
            f"Discord como: <b style='color: {THEME_DARK['accent']};'>mermer45</b>"
        )
        contacto_label.setWordWrap(True)
        # Le damos un margen superior para que no quede pegado al botón
        contacto_label.setStyleSheet("margin-top: 20px; font-size: 11pt;")
        layout.addWidget(contacto_label)

        layout.addStretch()

    def abrir_kofi(self):
        QDesktopServices.openUrl(QUrl("https://ko-fi.com/xannystar"))