import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter

from Conf_idioma.idioma_manager import tr
from ui.styles import THEME_DARK, obtener_familia_fuente_actual


def draw_progress_bar(painter, rect, state, started_at):
    track_rect = QRectF(rect)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QColor(THEME_DARK["outline"]))
    painter.setBrush(QColor(THEME_DARK["track"]))
    painter.drawRoundedRect(track_rect, track_rect.height() / 2, track_rect.height() / 2)

    if state in ("completed", "error"):
        fill_color = THEME_DARK["error"] if state == "error" else THEME_DARK["success"]
        fill_rect = QRectF(track_rect)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(fill_color))
        painter.drawRoundedRect(fill_rect, fill_rect.height() / 2, fill_rect.height() / 2)

    labels = {
        "pending": tr("progreso_pendiente"),
        "downloading": _downloading_label(started_at),
        "completed": tr("progreso_completado"),
        "error": tr("progreso_error"),
    }
    label_colors = {
        "pending": THEME_DARK["secondary"],
        "downloading": THEME_DARK["accent"],
        "completed": THEME_DARK["foreground"],
        "error": THEME_DARK["foreground"],
    }
    painter.setPen(QColor(label_colors.get(state, THEME_DARK["secondary"])))
    painter.setFont(
        QFont(
            obtener_familia_fuente_actual(),
            7,
            QFont.Weight.Bold,
        )
    )
    painter.drawText(
        track_rect,
        Qt.AlignmentFlag.AlignCenter,
        labels.get(state, tr("progreso_pendiente")),
    )
    painter.restore()


def _downloading_label(started_at):
    elapsed = max(0.0, time.monotonic() - started_at) if started_at else 0.0
    dots = int(elapsed / 0.4) % 3 + 1
    return tr("progreso_descargando", puntos="." * dots)