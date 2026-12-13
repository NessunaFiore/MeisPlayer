"""Etiqueta con elipsis que anima desplazamiento horizontal (marquee) al pasar el mouse."""

from PySide6.QtCore import QRect, QTimer, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget


class MarqueeLabel(QWidget):
    def __init__(self, text: str = "", color: str = "#ffffff", parent=None):
        super().__init__(parent)
        self._text = text
        self._color = QColor(color)
        self._offset = 0
        self._gap = 48
        self._hovered = False
        self._align = Qt.AlignmentFlag.AlignLeft

        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._tick)
        self._update_height()

    def setText(self, text: str) -> None:
        text = text or ""
        if text == self._text:
            return
        self._text = text
        self._offset = 0
        self.update()

    def text(self) -> str:
        return self._text

    def setAlignment(self, align) -> None:
        self._align = align
        self.update()

    def clear(self) -> None:
        self.setText("")

    def setTextColor(self, color: str) -> None:
        self._color = QColor(color)
        self.update()

    def setFont(self, font) -> None:
        super().setFont(font)
        self._update_height()

    def _update_height(self) -> None:
        fm = QFontMetrics(self.font())
        self.setFixedHeight(fm.height() + 4)

    def _needs_scroll(self) -> bool:
        if not self._text:
            return False
        fm = QFontMetrics(self.font())
        return fm.horizontalAdvance(self._text) > max(1, self.width())

    def enterEvent(self, event) -> None:
        self._hovered = True
        if self._needs_scroll():
            self._offset = 0
            self._timer.start()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._timer.stop()
        self._offset = 0
        self.update()
        super().leaveEvent(event)

    def _tick(self) -> None:
        if not self._hovered or not self._needs_scroll():
            self._timer.stop()
            self._offset = 0
            self.update()
            return
        fm = QFontMetrics(self.font())
        total = fm.horizontalAdvance(self._text) + self._gap
        self._offset += 2
        if self._offset >= total:
            self._offset = 0
        self.update()

    def paintEvent(self, event) -> None:
        if not self._text:
            return
        p = QPainter(self)
        p.setFont(self.font())
        p.setPen(self._color)
        fm = QFontMetrics(self.font())
        w = self.width()
        h = self.height()

        if not self._hovered or not self._needs_scroll():
            elided = fm.elidedText(self._text, Qt.TextElideMode.ElideRight, w)
            p.drawText(QRect(0, 0, w, h), int(Qt.AlignmentFlag.AlignVCenter | self._align), elided)
            return

        text_w = fm.horizontalAdvance(self._text)
        x1 = -self._offset
        x2 = x1 + text_w + self._gap
        p.drawText(QRect(x1, 0, text_w + 4, h), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self._text)
        if x2 < w:
            p.drawText(QRect(x2, 0, text_w + 4, h), int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self._text)
