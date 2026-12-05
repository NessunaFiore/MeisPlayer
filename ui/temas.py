import os

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from Conf_idioma.idioma_manager import tr
from ui.styles import THEME_DARK, resource_path
from ui.theme_manager import Theme, theme_manager


class TemasPage(QWidget):
    aplicar_tema_solicitado = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(12)

        title = QLabel(tr("temas_titulo"))
        title.setStyleSheet(
            f"font-size: 20pt; font-weight: 700; color: {THEME_DARK['accent']};"
        )
        layout.addWidget(title)

        description = QLabel(tr("temas_descripcion"))
        description.setWordWrap(True)
        layout.addWidget(description)

        self.current_theme_labels = {}
        for theme in theme_manager.themes:
            layout.addWidget(self._create_theme_card(theme))
        layout.addStretch()

        self.mostrar_tema_actual(theme_manager.current_theme_id)

    def _create_theme_card(self, theme: Theme):
        theme_id = theme.theme_id
        theme_card = QFrame()
        theme_card.setObjectName("songPanel")
        card_layout = QHBoxLayout(theme_card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(18)

        preview = QLabel()
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.setFixedSize(180, 118)
        preview.setStyleSheet(
            f"background-color: {THEME_DARK['field']}; border-radius: 10px;"
        )
        image_path = resource_path(theme.preview_path)
        if os.path.isfile(image_path):
            pixmap = QPixmap(image_path)
            if not pixmap.isNull():
                preview.setPixmap(
                    pixmap.scaled(
                        QSize(170, 108),
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
            else:
                print(f"No se pudo cargar la vista previa del tema: {image_path}")
                preview.setText(tr("temas_preview_no_disp"))
        else:
            print(f"No se encontró la vista previa del tema: {image_path}")
            preview.setText(tr("temas_preview_no_disp"))
        card_layout.addWidget(preview, 1)

        details = QVBoxLayout()
        theme_name = QLabel(theme.name)
        theme_name.setStyleSheet("font-size: 14pt; font-weight: 700;")
        details.addWidget(theme_name)

        current_theme_label = QLabel(tr("temas_actual"))
        current_theme_label.setStyleSheet(
            f"color: {THEME_DARK['accent']}; font-weight: 700;"
        )
        self.current_theme_labels[theme_id] = current_theme_label
        details.addWidget(current_theme_label)
        select_theme_button = QPushButton(tr("temas_seleccionar"))

        def emit_theme_selection():
            self.aplicar_tema_solicitado.emit(theme_id)

        select_theme_button.clicked.connect(emit_theme_selection)
        details.addWidget(
            select_theme_button,
            alignment=Qt.AlignmentFlag.AlignLeft,
        )
        details.addStretch()
        card_layout.addLayout(details)
        return theme_card

    def mostrar_tema_actual(self, theme_id):
        for current_theme_id, label in self.current_theme_labels.items():
            label.setVisible(current_theme_id == theme_id)