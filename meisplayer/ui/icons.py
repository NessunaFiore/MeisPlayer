"""Iconos vectoriales ligeros para el reproductor (sin depender de recursos externos)."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF


def theme_color(key: str, default: str = "#e6e6e6") -> str:
    try:
        from ui.styles import THEME_DARK

        return THEME_DARK.get(key, default)
    except Exception:
        return default


def _canvas(size: int = 24):
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    return pm, p


def _pen(color: str, width: float = 1.9) -> QPen:
    return QPen(QColor(color), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def make_player_icon(name: str, color: str = None, size: int = 24, active: bool = False) -> QIcon:
    col = color or theme_color("icon", "#e6e6e6")
    pm, p = _canvas(size)
    p.scale(size / 24.0, size / 24.0)
    p.setPen(_pen(col))
    p.setBrush(Qt.BrushStyle.NoBrush)

    if name == "play":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(col))
        p.drawPolygon(QPolygonF([QPointF(7, 5), QPointF(7, 19), QPointF(19, 12)]))
    elif name == "pause":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(col))
        p.drawRoundedRect(QRectF(6.5, 5, 3.8, 14), 1.2, 1.2)
        p.drawRoundedRect(QRectF(13.7, 5, 3.8, 14), 1.2, 1.2)
    elif name == "prev":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(col))
        p.drawRoundedRect(QRectF(5, 6, 2.5, 12), 1, 1)
        p.drawPolygon(QPolygonF([QPointF(18, 6), QPointF(18, 18), QPointF(8.5, 12)]))
    elif name == "next":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(col))
        p.drawRoundedRect(QRectF(16.5, 6, 2.5, 12), 1, 1)
        p.drawPolygon(QPolygonF([QPointF(6, 6), QPointF(6, 18), QPointF(15.5, 12)]))
    elif name == "shuffle":
        path = QPainterPath()
        path.moveTo(4, 7)
        path.lineTo(9, 7)
        path.lineTo(15, 17)
        path.lineTo(20, 17)
        path.moveTo(4, 17)
        path.lineTo(9, 17)
        path.lineTo(15, 7)
        path.lineTo(20, 7)
        p.drawPath(path)
        p.drawLine(QPointF(18, 5), QPointF(20.5, 7))
        p.drawLine(QPointF(18, 9), QPointF(20.5, 7))
        p.drawLine(QPointF(18, 15), QPointF(20.5, 17))
        p.drawLine(QPointF(18, 19), QPointF(20.5, 17))
    elif name in ("repeat", "repeat_one"):
        p.drawRoundedRect(QRectF(4.5, 6.5, 15, 11), 3.5, 3.5)
        p.drawLine(QPointF(16, 4.5), QPointF(18.5, 6.5))
        p.drawLine(QPointF(16, 8.5), QPointF(18.5, 6.5))
        if name == "repeat_one":
            f = QFont("Segoe UI", 7, QFont.Weight.Bold)
            p.setFont(f)
            p.drawText(QRectF(4.5, 6.5, 15, 11), Qt.AlignmentFlag.AlignCenter, "1")
    elif name == "lyrics":
        p.drawRoundedRect(QRectF(9, 3.5, 6, 9.5), 3, 3)
        p.drawArc(QRectF(6.5, 7, 11, 9), 180 * 16, 180 * 16)
        p.drawLine(QPointF(12, 16), QPointF(12, 20))
        p.drawLine(QPointF(8.5, 20), QPointF(15.5, 20))
    elif name == "queue":
        p.drawLine(QPointF(4, 7), QPointF(20, 7))
        p.drawLine(QPointF(4, 12), QPointF(20, 12))
        p.drawLine(QPointF(4, 17), QPointF(14, 17))
    elif name == "volume":
        p.drawPolygon(QPolygonF([
            QPointF(4, 10), QPointF(8, 10), QPointF(12, 6),
            QPointF(12, 18), QPointF(8, 14), QPointF(4, 14),
        ]))
        p.drawArc(QRectF(12.5, 8.5, 4.5, 7), -60 * 16, 120 * 16)
        p.drawArc(QRectF(14.5, 6, 5.5, 12), -60 * 16, 120 * 16)
    elif name == "mini":
        p.drawRoundedRect(QRectF(3.5, 5, 17, 14), 2, 2)
        p.setBrush(QColor(col))
        p.drawRoundedRect(QRectF(11.5, 11.5, 7, 5.5), 1, 1)
    elif name == "fullscreen":
        p.drawPolyline(QPolygonF([QPointF(4, 9), QPointF(4, 4), QPointF(9, 4)]))
        p.drawPolyline(QPolygonF([QPointF(15, 4), QPointF(20, 4), QPointF(20, 9)]))
        p.drawPolyline(QPolygonF([QPointF(20, 15), QPointF(20, 20), QPointF(15, 20)]))
        p.drawPolyline(QPolygonF([QPointF(9, 20), QPointF(4, 20), QPointF(4, 15)]))
    elif name == "close":
        p.drawLine(QPointF(6, 6), QPointF(18, 18))
        p.drawLine(QPointF(18, 6), QPointF(6, 18))
    elif name == "nav":
        p.drawEllipse(3, 3, 18, 18)
        p.setBrush(QColor(col))
        p.drawPolygon(QPolygonF([QPointF(10, 8), QPointF(10, 16), QPointF(16, 12)]))
    elif name == "more":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(col))
        for cx in (6.5, 12.0, 17.5):
            p.drawEllipse(QPointF(cx, 12.0), 1.7, 1.7)
    elif name == "heart":
        path = QPainterPath()
        path.moveTo(12, 19.5)
        path.cubicTo(5, 14.5, 3.5, 9.5, 6.5, 6.5)
        path.cubicTo(8.5, 4.5, 11, 5.5, 12, 7.5)
        path.cubicTo(13, 5.5, 15.5, 4.5, 17.5, 6.5)
        path.cubicTo(20.5, 9.5, 19, 14.5, 12, 19.5)
        p.drawPath(path)
    elif name == "heart_filled":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(col))
        path = QPainterPath()
        path.moveTo(12, 19.5)
        path.cubicTo(5, 14.5, 3.5, 9.5, 6.5, 6.5)
        path.cubicTo(8.5, 4.5, 11, 5.5, 12, 7.5)
        path.cubicTo(13, 5.5, 15.5, 4.5, 17.5, 6.5)
        path.cubicTo(20.5, 9.5, 19, 14.5, 12, 19.5)
        p.drawPath(path)
    elif name == "plus":
        p.drawLine(QPointF(12, 5), QPointF(12, 19))
        p.drawLine(QPointF(5, 12), QPointF(19, 12))
    elif name == "music":
        p.drawLine(QPointF(9, 17), QPointF(9, 6))
        p.drawLine(QPointF(18, 15), QPointF(18, 4))
        p.drawLine(QPointF(9, 6), QPointF(18, 4))
        p.drawEllipse(QPointF(7, 17.5), 2.2, 1.8)
        p.drawEllipse(QPointF(16, 15.5), 2.2, 1.8)
    elif name == "download":
        p.drawLine(QPointF(12, 4), QPointF(12, 15))
        p.drawPolyline(QPolygonF([QPointF(8, 11), QPointF(12, 15), QPointF(16, 11)]))
        p.drawPolyline(QPolygonF([QPointF(5, 17), QPointF(5, 19.5), QPointF(19, 19.5), QPointF(19, 17)]))
    elif name == "check":
        p.drawPolyline(QPolygonF([QPointF(5, 12.5), QPointF(10, 17.5), QPointF(19, 7.5)]))
    elif name == "link":
        p.drawRoundedRect(3.5, 9.0, 8.5, 6.0, 3.0, 3.0)
        p.drawRoundedRect(12.0, 9.0, 8.5, 6.0, 3.0, 3.0)
        p.drawLine(QPointF(9.0, 12.0), QPointF(15.0, 12.0))
    elif name == "disc":
        p.drawEllipse(4, 4, 16, 16)
        p.drawEllipse(10, 10, 4, 4)
    elif name == "user":
        p.drawEllipse(8.5, 4.5, 7, 7)
        path = QPainterPath()
        path.moveTo(4.5, 19.5)
        path.cubicTo(4.5, 14.5, 19.5, 14.5, 19.5, 19.5)
        p.drawPath(path)
    elif name == "radio":
        p.drawEllipse(QPointF(12, 12), 2.2, 2.2)
        p.drawArc(7, 7, 10, 10, 40 * 16, 100 * 16)
        p.drawArc(7, 7, 10, 10, 220 * 16, 100 * 16)
        p.drawArc(3.5, 3.5, 17, 17, 40 * 16, 100 * 16)
        p.drawArc(3.5, 3.5, 17, 17, 220 * 16, 100 * 16)
    elif name == "folder":
        path = QPainterPath()
        path.moveTo(3.5, 7.5)
        path.lineTo(9.5, 7.5)
        path.lineTo(11.5, 9.5)
        path.lineTo(20.5, 9.5)
        path.lineTo(20.5, 18.5)
        path.lineTo(3.5, 18.5)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "info":
        p.drawEllipse(4, 4, 16, 16)
        p.drawLine(QPointF(12, 11), QPointF(12, 16.5))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(col))
        p.drawEllipse(QPointF(12, 8), 1.2, 1.2)
    elif name == "trash":
        p.drawLine(QPointF(5, 7), QPointF(19, 7))
        p.drawLine(QPointF(9, 7), QPointF(9.5, 4.5))
        p.drawLine(QPointF(15, 7), QPointF(14.5, 4.5))
        p.drawLine(QPointF(9.5, 4.5), QPointF(14.5, 4.5))
        p.drawRoundedRect(6.5, 7, 11, 13, 2, 2)
        p.drawLine(QPointF(10, 10.5), QPointF(10, 16.5))
        p.drawLine(QPointF(14, 10.5), QPointF(14, 16.5))
    elif name == "refresh":
        p.drawArc(5, 5, 14, 14, 30 * 16, 290 * 16)
        p.drawPolyline(QPolygonF([QPointF(16, 4.5), QPointF(18.5, 7.5), QPointF(15, 9)]))
    elif name == "chevron_right":
        p.drawPolyline(QPolygonF([QPointF(9, 6), QPointF(15, 12), QPointF(9, 18)]))

    if active:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(col))
        p.drawEllipse(QPointF(12, 21.5), 1.6, 1.6)

    p.end()
    return QIcon(pm)


def load_resource_pixmap(rel_path: str, size: int = 20, tint_color: str = None) -> QPixmap:
    """Carga un PNG de recursos/ (compatible con PyInstaller) y opcionalmente lo tiñe."""
    import os
    import sys

    candidates = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", "")
        if meipass:
            candidates.append(os.path.join(meipass, rel_path))
        candidates.append(os.path.join(os.path.dirname(sys.executable), rel_path))
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    candidates.append(os.path.join(root, rel_path))

    for path in candidates:
        if os.path.isfile(path):
            pm = QPixmap(path)
            if not pm.isNull():
                scaled = pm.scaled(
                    size, size,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                if not tint_color:
                    return scaled
                tinted = QPixmap(scaled.size())
                tinted.fill(Qt.GlobalColor.transparent)
                p = QPainter(tinted)
                p.drawPixmap(0, 0, scaled)
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
                p.fillRect(tinted.rect(), QColor(tint_color))
                p.end()
                return tinted
    return QPixmap()
