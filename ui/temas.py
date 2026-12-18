"""Página de Temas (Hito 8): círculos divididos en diagonal, RGB desplegable y Vinil."""

import os

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from Conf_idioma.idioma_manager import tr
from meisplayer.ui.icons import make_player_icon
from meisplayer.ui.theme import (
    ColorPalette,
    CustomRgbSection,
    PRESET_PALETTES,
    live_theme_bus,
)
from meisplayer.ui.theme.glass_engine import liquid_glass_engine
from meisplayer.ui.toggle_switch import ToggleSwitch
from meisplayer.ui.widgets.safe_controls import SafeSlider
from ui.styles import THEME_DARK, resource_path
from ui.theme_manager import Theme, theme_manager


class _DiagonalSwatchButton(QWidget):
    """Muestra una paleta como un círculo dividido en diagonal con sus 2 colores predominantes."""

    clicked = Signal(str)

    CIRCLE_SIZE = 72

    def __init__(self, palette: ColorPalette, parent=None) -> None:
        super().__init__(parent)
        self.palette = palette
        self._active = False
        self._hovered = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"{palette.name}\n{palette.description}")
        self.setFixedWidth(134)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self._circle = _DiagonalCircleCanvas(
            color_top=palette.colors.get("background", palette.secondary),
            color_bottom=palette.colors.get("accent", palette.primary),
            size=self.CIRCLE_SIZE,
            parent=self,
        )
        layout.addWidget(self._circle, alignment=Qt.AlignmentFlag.AlignHCenter)

        self._lbl_name = QLabel(palette.name, self)
        self._lbl_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_name.setWordWrap(True)
        self._lbl_name.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        self._lbl_name.setStyleSheet("background: transparent;")
        layout.addWidget(self._lbl_name)

        self._lbl_active = QLabel(tr("temas_actual"), self)
        self._lbl_active.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_active.setStyleSheet("font-size: 8pt; font-weight: 700; background: transparent;")
        self._lbl_active.setVisible(False)
        layout.addWidget(self._lbl_active)

    def set_active(self, active: bool) -> None:
        self._active = bool(active)
        self._circle.set_active(self._active)
        self._lbl_active.setVisible(self._active)
        self.refresh_theme()

    def refresh_theme(self) -> None:
        fg = THEME_DARK.get("foreground", "#FFFFFF")
        accent = THEME_DARK.get("accent", "#E879B9")
        self._lbl_name.setStyleSheet(
            f"color: {accent if self._active else fg}; background: transparent;"
        )
        self._lbl_active.setStyleSheet(
            f"color: {accent}; font-size: 8pt; font-weight: 700; background: transparent;"
        )
        self._circle.update()

    def enterEvent(self, event) -> None:
        self._hovered = True
        self._circle.set_hovered(True)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._circle.set_hovered(False)
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.palette.palette_id)
        super().mouseReleaseEvent(event)


class _DiagonalCircleCanvas(QWidget):
    """Círculo vectorial dividido por una línea diagonal en dos mitades de color."""

    def __init__(self, color_top: str, color_bottom: str, size: int = 72, parent=None) -> None:
        super().__init__(parent)
        self._color_top = QColor(color_top)
        self._color_bottom = QColor(color_bottom)
        self._active = False
        self._hovered = False
        self.setFixedSize(size, size)

    def set_active(self, active: bool) -> None:
        self._active = bool(active)
        self.update()

    def set_hovered(self, hovered: bool) -> None:
        self._hovered = bool(hovered)
        self.update()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        margin = 5.0
        rect = QRectF(margin, margin, self.width() - 2 * margin, self.height() - 2 * margin)

        # Anillo exterior de estado activo / hover
        if self._active or self._hovered:
            ring_color = QColor(THEME_DARK.get("accent", "#E879B9"))
            if not self._active:
                ring_color.setAlpha(150)
            p.setPen(QPen(ring_color, 2.5 if self._active else 1.8))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(rect.adjusted(-2.5, -2.5, 2.5, 2.5))

        # Recorte circular para las dos mitades diagonales
        clip = QPainterPath()
        clip.addEllipse(rect)
        p.save()
        p.setClipPath(clip)

        # Mitad superior-izquierda (color 1)
        tri_top = QPolygonF(
            [
                QPointF(rect.left(), rect.top()),
                QPointF(rect.right(), rect.top()),
                QPointF(rect.left(), rect.bottom()),
            ]
        )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._color_top)
        p.drawPolygon(tri_top)

        # Mitad inferior-derecha (color 2)
        tri_bot = QPolygonF(
            [
                QPointF(rect.right(), rect.top()),
                QPointF(rect.right(), rect.bottom()),
                QPointF(rect.left(), rect.bottom()),
            ]
        )
        p.setBrush(self._color_bottom)
        p.drawPolygon(tri_bot)

        # Línea diagonal divisoria limpia
        divider = QColor(255, 255, 255, 70)
        p.setPen(QPen(divider, 1.4))
        p.drawLine(QPointF(rect.left(), rect.bottom()), QPointF(rect.right(), rect.top()))
        p.restore()

        # Borde fino del círculo
        outline = QColor(THEME_DARK.get("outline", "#3A2D47"))
        p.setPen(QPen(outline, 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(rect)
        p.end()


class _CollapsibleRgbDropdown(QFrame):
    """Menú desplegable limpio para el selector RGB personalizado."""

    def __init__(self, rgb_section: CustomRgbSection, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("songPanel")
        self._rgb_section = rgb_section
        self._expanded = False

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(8)

        self.btn_toggle = QPushButton("Color personalizado (RGB)", self)
        self.btn_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle.setCheckable(True)
        self.btn_toggle.setChecked(False)
        self.btn_toggle.clicked.connect(self._toggle)
        root.addWidget(self.btn_toggle)

        self._rgb_section.setParent(self)
        self._rgb_section.setVisible(False)
        root.addWidget(self._rgb_section)

        self.refresh_theme()

    @property
    def is_expanded(self) -> bool:
        return self._expanded

    def set_expanded(self, expanded: bool) -> None:
        self._expanded = bool(expanded)
        self.btn_toggle.setChecked(self._expanded)
        self._rgb_section.setVisible(self._expanded)
        self.refresh_theme()

    def _toggle(self) -> None:
        self.set_expanded(not self._expanded)

    def refresh_theme(self) -> None:
        fg = THEME_DARK.get("foreground", "#FFFFFF")
        accent = THEME_DARK.get("accent", "#E879B9")
        hover = THEME_DARK.get("hover", "#35172F")
        icon_name = "chevron_right"
        self.btn_toggle.setIcon(
            make_player_icon(icon_name, accent if self._expanded else fg, 14)
        )
        self.btn_toggle.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {accent if self._expanded else fg}; "
            "border: none; border-radius: 6px; padding: 6px 4px; text-align: left; "
            "font-size: 10.5pt; font-weight: 700; }}"
            f"QPushButton:hover {{ background: {hover}; }}"
        )
        self._rgb_section.refresh_theme()


class TemasPage(QWidget):
    aplicar_tema_solicitado = Signal(str)
    rgb_personalizado_solicitado = Signal(str, str)
    rgb_restablecer_solicitado = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}")

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(30, 26, 30, 26)
        layout.setSpacing(16)

        self._title_label = QLabel(tr("temas_titulo"), content)
        layout.addWidget(self._title_label)

        self._desc_label = QLabel(
            "Elige una paleta de color o despliega el selector RGB personalizado para cambiar los tonos en vivo.",
            content,
        )
        self._desc_label.setWordWrap(True)
        layout.addWidget(self._desc_label)

        # ---- 1. Paletas predeterminadas (círculos divididos en diagonal) ----
        lbl_palettes = QLabel("Paletas de color", content)
        lbl_palettes.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
        lbl_palettes.setStyleSheet("background: transparent;")
        layout.addWidget(lbl_palettes)

        palettes_card = QFrame(content)
        palettes_card.setObjectName("songPanel")
        palettes_row = QHBoxLayout(palettes_card)
        palettes_row.setContentsMargins(16, 14, 16, 14)
        palettes_row.setSpacing(14)

        self._palette_cards = {}
        for palette in PRESET_PALETTES:
            swatch = _DiagonalSwatchButton(palette, palettes_card)
            swatch.clicked.connect(self.aplicar_tema_solicitado.emit)
            palettes_row.addWidget(swatch)
            self._palette_cards[palette.palette_id] = swatch
        palettes_row.addStretch(1)
        layout.addWidget(palettes_card)

        # ---- 2. Selector RGB personalizado como menú desplegable ----
        primary, secondary = theme_manager.get_custom_rgb()
        self.rgb_section = CustomRgbSection(primary, secondary, content)
        self.rgb_section.rgb_changed.connect(self.rgb_personalizado_solicitado.emit)
        self.rgb_section.reset_requested.connect(self.rgb_restablecer_solicitado.emit)
        self.rgb_dropdown = _CollapsibleRgbDropdown(self.rgb_section, content)
        layout.addWidget(self.rgb_dropdown)

        # ---- 3. Liquid Glass (integrado dentro de Temas) ----
        self.glass_card = self._create_liquid_glass_card(content)
        layout.addWidget(self.glass_card)

        # ---- 4. Tema especial Vinil ----
        lbl_special = QLabel("Tema especial", content)
        lbl_special.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
        lbl_special.setStyleSheet("background: transparent;")
        layout.addWidget(lbl_special)

        self.current_theme_labels = {}
        vinyl_theme = theme_manager.get_theme("vinyl")
        layout.addWidget(self._create_vinyl_card(vinyl_theme))
        layout.addStretch(1)

        scroll.setWidget(content)
        outer.addWidget(scroll)

        self._refresh_theme_styles()
        self.mostrar_tema_actual(theme_manager.current_theme_id)
        live_theme_bus.theme_changed.connect(self._on_live_theme_changed)

    def _create_liquid_glass_card(self, parent: QWidget) -> QFrame:
        card = QFrame(parent)
        card.setObjectName("songPanel")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 14, 16, 14)
        cl.setSpacing(10)

        top_row = QHBoxLayout()
        top_row.setSpacing(10)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        lbl_title = QLabel("Transparencias", card)
        lbl_title.setFont(QFont("Segoe UI", 12, QFont.Weight.Bold))
        lbl_title.setStyleSheet("background: transparent;")
        title_col.addWidget(lbl_title)

        self._lbl_glass_backend = QLabel(
            f"Transparencia de ventana para ver detrás de la app · {liquid_glass_engine.backend_label}",
            card,
        )
        self._lbl_glass_backend.setWordWrap(True)
        self._lbl_glass_backend.setStyleSheet("font-size: 8.5pt; background: transparent;")
        title_col.addWidget(self._lbl_glass_backend)
        top_row.addLayout(title_col, 1)

        self.glass_switch = ToggleSwitch(
            checked=liquid_glass_engine.enabled, parent=card
        )
        self.glass_switch.toggled.connect(self._on_glass_toggled)
        top_row.addWidget(self.glass_switch)
        cl.addLayout(top_row)

        self._glass_intensity_wrap = QWidget(card)
        self._glass_intensity_wrap.setStyleSheet("background: transparent;")
        il = QVBoxLayout(self._glass_intensity_wrap)
        il.setContentsMargins(0, 2, 0, 0)
        il.setSpacing(4)

        self._lbl_glass_intensity = QLabel(
            f"Nivel de transparencia: {liquid_glass_engine.intensity}%",
            self._glass_intensity_wrap,
        )
        self._lbl_glass_intensity.setStyleSheet("font-size: 9pt; background: transparent;")
        il.addWidget(self._lbl_glass_intensity)

        self.glass_intensity_slider = SafeSlider(
            Qt.Orientation.Horizontal, self._glass_intensity_wrap
        )
        self.glass_intensity_slider.setRange(0, 100)
        self.glass_intensity_slider.setValue(liquid_glass_engine.intensity)
        self.glass_intensity_slider.setFixedHeight(22)
        self.glass_intensity_slider.sliderMoved.connect(
            lambda v: self._lbl_glass_intensity.setText(f"Nivel de transparencia: {int(v)}%")
        )
        self.glass_intensity_slider.value_committed.connect(self._on_glass_intensity_committed)
        il.addWidget(self.glass_intensity_slider)

        self._glass_intensity_wrap.setVisible(liquid_glass_engine.enabled)
        cl.addWidget(self._glass_intensity_wrap)
        return card

    def _on_glass_toggled(self, checked: bool) -> None:
        self._glass_intensity_wrap.setVisible(checked)
        liquid_glass_engine.set_enabled(checked, save=True)
        self._refresh_glass_slider_style()

    def _on_glass_intensity_committed(self, value: int) -> None:
        clamped = max(0, min(100, int(value)))
        self._lbl_glass_intensity.setText(f"Nivel de transparencia: {clamped}%")
        liquid_glass_engine.set_intensity(clamped, save=True)

    def _refresh_glass_slider_style(self) -> None:
        self.glass_intensity_slider.setStyleSheet(
            SafeSlider.build_stylesheet(
                accent=THEME_DARK.get("accent", "#E879B9"),
                track=THEME_DARK.get("track", "rgba(255,255,255,0.22)"),
                handle=THEME_DARK.get("foreground", "#FFFFFF"),
                groove_height=5,
                handle_size=13,
            )
        )

    def _create_vinyl_card(self, theme: Theme) -> QFrame:
        theme_id = theme.theme_id
        theme_card = QFrame()
        theme_card.setObjectName("songPanel")
        card_layout = QHBoxLayout(theme_card)
        card_layout.setContentsMargins(16, 14, 16, 14)
        card_layout.setSpacing(18)

        preview = QLabel()
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.setFixedSize(180, 114)
        self._vinyl_preview = preview
        image_path = resource_path(theme.preview_path)
        if os.path.isfile(image_path):
            pixmap = QPixmap(image_path)
            if not pixmap.isNull():
                preview.setPixmap(
                    pixmap.scaled(
                        QSize(170, 104),
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
            else:
                preview.setText(tr("temas_preview_no_disp"))
        else:
            preview.setText(tr("temas_preview_no_disp"))
        card_layout.addWidget(preview)

        details = QVBoxLayout()
        theme_name = QLabel(theme.name)
        theme_name.setStyleSheet("font-size: 14pt; font-weight: 700; background: transparent;")
        details.addWidget(theme_name)

        vinyl_note = QLabel(
            "Diseño clásico de tocadiscos. Cambiar a o desde Vinil reinicia la ventana."
        )
        vinyl_note.setWordWrap(True)
        vinyl_note.setStyleSheet("font-size: 8.5pt; background: transparent;")
        self._vinyl_note = vinyl_note
        details.addWidget(vinyl_note)

        current_theme_label = QLabel(tr("temas_actual"))
        self.current_theme_labels[theme_id] = current_theme_label
        details.addWidget(current_theme_label)

        select_theme_button = QPushButton(tr("temas_seleccionar"))
        select_theme_button.setCursor(Qt.CursorShape.PointingHandCursor)
        select_theme_button.clicked.connect(
            lambda: self.aplicar_tema_solicitado.emit(theme_id)
        )
        details.addWidget(select_theme_button, alignment=Qt.AlignmentFlag.AlignLeft)
        details.addStretch()
        card_layout.addLayout(details, 1)
        return theme_card

    def _on_live_theme_changed(self, theme_id: str) -> None:
        self._refresh_theme_styles()
        self.mostrar_tema_actual(theme_id)

    def _refresh_theme_styles(self) -> None:
        self._title_label.setStyleSheet(
            f"font-size: 20pt; font-weight: 700; color: {THEME_DARK['accent']}; background: transparent;"
        )
        self._desc_label.setStyleSheet(
            f"color: {THEME_DARK['secondary']}; background: transparent;"
        )
        self._vinyl_preview.setStyleSheet(
            f"background-color: {THEME_DARK['field']}; border-radius: 10px;"
        )
        self._vinyl_note.setStyleSheet(
            f"color: {THEME_DARK['secondary']}; font-size: 8.5pt; background: transparent;"
        )
        for label in self.current_theme_labels.values():
            label.setStyleSheet(
                f"color: {THEME_DARK['accent']}; font-weight: 700; background: transparent;"
            )
        for card in self._palette_cards.values():
            card.refresh_theme()
        self.rgb_dropdown.refresh_theme()
        self._lbl_glass_backend.setStyleSheet(
            f"color: {THEME_DARK['secondary']}; font-size: 8.5pt; background: transparent;"
        )
        self._lbl_glass_intensity.setStyleSheet(
            f"color: {THEME_DARK['foreground']}; font-size: 9pt; background: transparent;"
        )
        self._refresh_glass_slider_style()

    def mostrar_tema_actual(self, theme_id: str) -> None:
        for pid, card in self._palette_cards.items():
            card.set_active(pid == theme_id)
        for current_theme_id, label in self.current_theme_labels.items():
            label.setVisible(current_theme_id == theme_id)
