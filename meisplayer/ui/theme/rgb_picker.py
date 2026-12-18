"""Selectores RGB en vivo para personalizar el color Primario y Secundario del tema."""

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from meisplayer.ui.widgets.safe_controls import SafeSlider as ClickableSlider
from meisplayer.ui.icons import theme_color
from meisplayer.ui.theme.palette import (
    DEFAULT_CUSTOM_PRIMARY,
    DEFAULT_CUSTOM_SECONDARY,
    normalize_hex,
)


class RgbColorPicker(QFrame):
    """Control individual con sliders R/G/B clicables, campo hexadecimal y muestra de color."""

    color_changed = Signal(str)  # "#RRGGBB"

    def __init__(
        self,
        title: str,
        initial_hex: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("rgbPickerCard")
        self._hex = normalize_hex(initial_hex, "#FFFFFF")
        self._updating = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(10)

        self._lbl_title = QLabel(title, self)
        self._lbl_title.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self._lbl_title.setStyleSheet("background: transparent;")
        header.addWidget(self._lbl_title)
        header.addStretch(1)

        self._swatch = QFrame(self)
        self._swatch.setFixedSize(26, 26)
        header.addWidget(self._swatch)

        self._hex_input = QLineEdit(self._hex, self)
        self._hex_input.setFixedWidth(96)
        self._hex_input.setMaxLength(7)
        self._hex_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._hex_input.editingFinished.connect(self._on_hex_edited)
        header.addWidget(self._hex_input)
        layout.addLayout(header)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)

        self._sliders = {}
        self._value_labels = {}
        channels = (
            ("R", "#E05252"),
            ("G", "#4CAF78"),
            ("B", "#4A90E2"),
        )
        for row, (ch, ch_accent) in enumerate(channels):
            lbl_ch = QLabel(ch, self)
            lbl_ch.setFixedWidth(16)
            lbl_ch.setStyleSheet("font-weight: 700; background: transparent;")

            slider = ClickableSlider(Qt.Orientation.Horizontal, self)
            slider.setRange(0, 255)
            slider.setStyleSheet(
                ClickableSlider.build_stylesheet(
                    accent=ch_accent,
                    groove_height=5,
                    handle_size=13,
                )
            )
            slider.valueChanged.connect(self._on_slider_changed)

            lbl_val = QLabel("0", self)
            lbl_val.setFixedWidth(30)
            lbl_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            lbl_val.setStyleSheet("background: transparent;")

            grid.addWidget(lbl_ch, row, 0)
            grid.addWidget(slider, row, 1)
            grid.addWidget(lbl_val, row, 2)
            self._sliders[ch] = slider
            self._value_labels[ch] = lbl_val

        layout.addLayout(grid)
        self.set_color(self._hex, emit_signal=False)
        self.refresh_theme()

    @property
    def hex_color(self) -> str:
        return self._hex

    def refresh_theme(self) -> None:
        surface = theme_color("surface", theme_color("field", "#1F1626"))
        border = theme_color("outline", "#3A2D47")
        self.setStyleSheet(
            f"QFrame#rgbPickerCard {{"
            f"  background-color: {surface};"
            f"  border: 1px solid {border};"
            f"  border-radius: 10px;"
            f"}}"
        )
        self._update_swatch()

    def set_color(self, hex_value: str, emit_signal: bool = False) -> None:
        normalized = normalize_hex(hex_value, self._hex)
        color = QColor(normalized)
        if not color.isValid():
            return

        self._updating = True
        self._hex = normalized
        vals = {"R": color.red(), "G": color.green(), "B": color.blue()}
        for ch, val in vals.items():
            self._sliders[ch].blockSignals(True)
            self._sliders[ch].setValue(val)
            self._sliders[ch].blockSignals(False)
            self._value_labels[ch].setText(str(val))
        self._hex_input.setText(normalized)
        self._update_swatch()
        self._updating = False

        if emit_signal:
            self.color_changed.emit(self._hex)

    def _update_swatch(self) -> None:
        border = theme_color("outline", "#666666")
        self._swatch.setStyleSheet(
            f"background-color: {self._hex}; border: 1px solid {border}; border-radius: 6px;"
        )

    def _on_slider_changed(self, _value: int) -> None:
        if self._updating:
            return
        r = self._sliders["R"].value()
        g = self._sliders["G"].value()
        b = self._sliders["B"].value()
        self._value_labels["R"].setText(str(r))
        self._value_labels["G"].setText(str(g))
        self._value_labels["B"].setText(str(b))
        new_hex = QColor(r, g, b).name().upper()
        self._hex = new_hex
        self._hex_input.setText(new_hex)
        self._update_swatch()
        self.color_changed.emit(new_hex)

    def _on_hex_edited(self) -> None:
        if self._updating:
            return
        entered = normalize_hex(self._hex_input.text(), self._hex)
        if entered != self._hex:
            self.set_color(entered, emit_signal=True)
        else:
            self._hex_input.setText(self._hex)


class CustomRgbSection(QFrame):
    """Sección completa de Personalizado RGB (Primario + Secundario + Restablecer)."""

    rgb_changed = Signal(str, str)  # (primary_hex, secondary_hex)
    reset_requested = Signal()

    def __init__(
        self,
        primary_hex: str = DEFAULT_CUSTOM_PRIMARY,
        secondary_hex: str = DEFAULT_CUSTOM_SECONDARY,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("songPanel")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("Personalizado RGB (en vivo)", self)
        title.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
        title.setStyleSheet("background: transparent;")
        header.addWidget(title)
        header.addStretch(1)

        self.btn_reset = QPushButton("Restablecer", self)
        self.btn_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset.clicked.connect(self._on_reset)
        header.addWidget(self.btn_reset)
        layout.addLayout(header)

        hint = QLabel(
            "Mueve los sliders o escribe el código hexadecimal para cambiar los colores "
            "al instante. Primario controla acentos y botones; Secundario controla el fondo.",
            self,
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("background: transparent;")
        self._lbl_hint = hint
        layout.addWidget(hint)

        pickers_row = QHBoxLayout()
        pickers_row.setSpacing(12)
        self.primary_picker = RgbColorPicker("Color primario", primary_hex, self)
        self.secondary_picker = RgbColorPicker("Color secundario", secondary_hex, self)
        self.primary_picker.color_changed.connect(self._emit_colors)
        self.secondary_picker.color_changed.connect(self._emit_colors)
        pickers_row.addWidget(self.primary_picker, 1)
        pickers_row.addWidget(self.secondary_picker, 1)
        layout.addLayout(pickers_row)
        self.refresh_theme()

    def set_colors(self, primary_hex: str, secondary_hex: str) -> None:
        self.primary_picker.set_color(primary_hex, emit_signal=False)
        self.secondary_picker.set_color(secondary_hex, emit_signal=False)

    def refresh_theme(self) -> None:
        self._lbl_hint.setStyleSheet(
            f"color: {theme_color('secondary', '#b0a4bd')}; font-size: 8.5pt; background: transparent;"
        )
        self.primary_picker.refresh_theme()
        self.secondary_picker.refresh_theme()

    def _emit_colors(self, _unused: str = "") -> None:
        self.rgb_changed.emit(
            self.primary_picker.hex_color,
            self.secondary_picker.hex_color,
        )

    def _on_reset(self) -> None:
        self.set_colors(DEFAULT_CUSTOM_PRIMARY, DEFAULT_CUSTOM_SECONDARY)
        self.reset_requested.emit()