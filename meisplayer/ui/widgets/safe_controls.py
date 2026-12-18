"""Controles seguros contra cambios fantasma (Hito 2): SafeSlider y SafeComboBox."""

from typing import Optional

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QWheelEvent
from PySide6.QtWidgets import QComboBox, QSlider, QStyle, QStyleOptionSlider, QWidget

from meisplayer.ui.icons import theme_color


class SafeSlider(QSlider):
    """
    Slider clicable y arrastrable que:
    - Salta inmediatamente al valor exacto con un clic o toque en cualquier punto.
    - Permite arrastrar suavemente la esfera sin saltos al soltar.
    - Ignora la rueda del mouse/trackpad para evitar cambios fantasma.
    - Solo reacciona a arrastres iniciados intencionalmente sobre el propio control.
    """

    value_committed = Signal(int)

    def __init__(
        self,
        orientation: Qt.Orientation = Qt.Orientation.Horizontal,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(orientation, parent)
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setTracking(True)
        self._dragging = False
        self._last_drag_value = self.value()
        self._hovered = False
        self.setMinimumHeight(20)
        self.setMouseTracking(True)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        """Pinta una pista redondeada y un pulgar 100% circular (nunca cuadrado)."""
        if self.orientation() != Qt.Orientation.Horizontal:
            super().paintEvent(event)
            return

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        cy = h / 2.0
        radius = 6.5 if (self._hovered or self._dragging) else 5.5
        pad = radius + 2.0
        track_h = 4.0
        track_w = max(1.0, w - 2.0 * pad)

        minimum = self.minimum()
        maximum = self.maximum()
        ratio = 0.0
        if maximum > minimum:
            ratio = max(0.0, min(1.0, (self.value() - minimum) / float(maximum - minimum)))

        fill_w = track_w * ratio
        thumb_x = pad + fill_w

        # Pista de fondo
        track_col = QColor(theme_color("foreground", "#ffffff"))
        track_col.setAlpha(55)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track_col)
        p.drawRoundedRect(QRectF(pad, cy - track_h / 2.0, track_w, track_h), track_h / 2.0, track_h / 2.0)

        # Progreso activo
        accent_col = QColor(theme_color("accent", "#e879b9"))
        if fill_w > 0.5:
            p.setBrush(accent_col)
            p.drawRoundedRect(QRectF(pad, cy - track_h / 2.0, fill_w, track_h), track_h / 2.0, track_h / 2.0)

        # Pulgar circular perfecto
        thumb_col = QColor(theme_color("foreground", "#ffffff"))
        p.setBrush(thumb_col)
        p.drawEllipse(QPointF(thumb_x, cy), radius, radius)
        p.end()

    @property
    def is_dragging(self) -> bool:
        return self._dragging

    @staticmethod
    def build_stylesheet(
        accent: Optional[str] = None,
        track: Optional[str] = None,
        handle: Optional[str] = None,
        groove_height: int = 4,
        handle_size: int = 12,
    ) -> str:
        """Genera el estilo del slider usando variables de color del tema activo."""
        accent_color = accent or theme_color("accent", "#e879b9")
        track_color = track or theme_color("outline", "rgba(255,255,255,0.22)")
        handle_color = handle or theme_color("foreground", "#ffffff")
        groove_radius = max(1, groove_height // 2)
        handle_radius = max(2, handle_size // 2)
        handle_margin = -max(1, (handle_size - groove_height) // 2)

        return (
            "QSlider{background:transparent;border:none;}"
            f"QSlider::groove:horizontal{{height:{groove_height}px;"
            f"background:{track_color};border-radius:{groove_radius}px;}}"
            f"QSlider::sub-page:horizontal{{height:{groove_height}px;"
            f"background:{accent_color};border-radius:{groove_radius}px;}}"
            f"QSlider::handle:horizontal{{width:{handle_size}px;height:{handle_size}px;"
            f"margin:{handle_margin}px 0;border-radius:{handle_radius}px;"
            f"background:{handle_color};border:none;}}"
        )

    def _value_from_point(self, point: QPointF) -> int:
        minimum = self.minimum()
        maximum = self.maximum()
        if maximum <= minimum:
            return minimum

        opt = QStyleOptionSlider()
        self.initStyleOption(opt)
        groove = self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider,
            opt,
            QStyle.SubControl.SC_SliderGroove,
            self,
        )
        handle = self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider,
            opt,
            QStyle.SubControl.SC_SliderHandle,
            self,
        )

        if self.orientation() == Qt.Orientation.Horizontal:
            handle_extent = max(1, handle.width())
            span_min = groove.x() + handle_extent / 2.0
            span_max = groove.x() + groove.width() - handle_extent / 2.0
            coord = point.x()
        else:
            handle_extent = max(1, handle.height())
            span_min = groove.y() + handle_extent / 2.0
            span_max = groove.y() + groove.height() - handle_extent / 2.0
            coord = point.y()

        span = span_max - span_min
        if span <= 1.0:
            return minimum

        clamped_coord = max(span_min, min(span_max, coord))
        relative_pos = int(round(clamped_coord - span_min))
        span_int = max(1, int(round(span)))

        if self.orientation() == Qt.Orientation.Horizontal:
            value = QStyle.sliderValueFromPosition(
                minimum, maximum, relative_pos, span_int, self.invertedAppearance()
            )
        else:
            value = QStyle.sliderValueFromPosition(
                minimum, maximum, relative_pos, span_int, not self.invertedAppearance()
            )
        return max(minimum, min(maximum, int(value)))

    def _begin_interaction(self, point: QPointF) -> None:
        if self.maximum() <= self.minimum():
            return
        self._dragging = True
        self.setSliderDown(True)
        target = self._value_from_point(point)
        self._last_drag_value = target
        self.setSliderPosition(target)
        self.setValue(target)
        self.sliderMoved.emit(target)

    def _update_interaction(self, point: QPointF) -> None:
        if not self._dragging or self.maximum() <= self.minimum():
            return
        target = self._value_from_point(point)
        self._last_drag_value = target
        self.setSliderPosition(target)
        self.setValue(target)
        self.sliderMoved.emit(target)

    def _end_interaction(self, point: Optional[QPointF] = None) -> None:
        if not self._dragging:
            return
        if point is not None and self.maximum() > self.minimum():
            target = self._value_from_point(point)
        else:
            target = max(self.minimum(), min(self.maximum(), self._last_drag_value))
        self._last_drag_value = target
        self.setSliderPosition(target)
        self.setValue(target)
        self._dragging = False
        self.setSliderDown(False)
        self.value_committed.emit(target)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._begin_interaction(event.position())
            event.accept()
            return
        event.ignore()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging and (event.buttons() & Qt.MouseButton.LeftButton):
            self._update_interaction(event.position())
            event.accept()
            return
        # Ignorar movimientos sin arrastre iniciado sobre este control (evita cambios fantasma)
        event.ignore()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._end_interaction(event.position())
            event.accept()
            return
        event.ignore()

    def wheelEvent(self, event: QWheelEvent) -> None:
        # Evita cambios fantasma al desplazarse con rueda o trackpad
        event.ignore()

    def event(self, ev: QEvent) -> bool:
        ev_type = ev.type()
        if ev_type == QEvent.Type.TouchBegin:
            points = ev.points()
            if points:
                self._begin_interaction(points[0].position())
                ev.accept()
                return True
        elif ev_type == QEvent.Type.TouchUpdate:
            points = ev.points()
            if points and self._dragging:
                self._update_interaction(points[0].position())
                ev.accept()
                return True
        elif ev_type in (QEvent.Type.TouchEnd, QEvent.Type.TouchCancel):
            if self._dragging:
                points = ev.points()
                pos = points[0].position() if points else None
                self._end_interaction(pos)
                ev.accept()
                return True
        return super().event(ev)


class SafeComboBox(QComboBox):
    """QComboBox que ignora la rueda del mouse si no tiene foco explícito."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if not self.hasFocus():
            event.ignore()
            return
        super().wheelEvent(event)
