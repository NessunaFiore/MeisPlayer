"""Miniaturas de carátulas en caché (JPEG) y cálculo de color dominante."""

import os
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage

from meisplayer.core.paths import covers_dir

THUMB_SIZE = 320
_DEFAULT_BG = QColor(34, 24, 46)


def thumb_path(key: str) -> str:
    return os.path.join(covers_dir(), f"{key}.jpg")


def has_thumbnail(key: str) -> bool:
    return bool(key) and os.path.exists(thumb_path(key))


def ensure_thumbnail(key: str, data: Optional[bytes]) -> bool:
    """Guarda miniatura si no existe. Seguro en hilos (solo QImage). Devuelve si existe."""
    if not key:
        return False
    if has_thumbnail(key):
        return True
    if not data:
        return False
    image = QImage()
    if not image.loadFromData(data) or image.isNull():
        return False
    image = image.scaled(
        THUMB_SIZE, THUMB_SIZE,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    tmp = thumb_path(key) + ".tmp"
    if not image.save(tmp, "JPG", 88):
        return False
    try:
        os.replace(tmp, thumb_path(key))
    except OSError:
        return False
    return True


def load_thumb_image(key: str) -> Optional[QImage]:
    if not has_thumbnail(key):
        return None
    image = QImage(thumb_path(key))
    return None if image.isNull() else image


def dominant_color_from_image(image: Optional[QImage]) -> QColor:
    """Calcula el color mayoritario de la carátula, ajustado para legibilidad
    con texto claro encima."""
    if image is None or image.isNull():
        return QColor(_DEFAULT_BG)
    small = image.scaled(
        24, 24,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    ).convertToFormat(QImage.Format.Format_RGB32)

    buckets = {}
    for y in range(small.height()):
        for x in range(small.width()):
            c = small.pixelColor(x, y)
            r, g, b = c.red(), c.green(), c.blue()
            # Ignorar blancos/negros extremos para preferir el color real de la portada
            sat = max(r, g, b) - min(r, g, b)
            weight = 2 + (sat // 32)
            key = (r >> 4, g >> 4, b >> 4)
            entry = buckets.get(key)
            if entry is None:
                buckets[key] = [weight, r * weight, g * weight, b * weight]
            else:
                entry[0] += weight
                entry[1] += r * weight
                entry[2] += g * weight
                entry[3] += b * weight

    if not buckets:
        return QColor(_DEFAULT_BG)
    best = max(buckets.values(), key=lambda v: v[0])
    w = best[0]
    color = QColor(best[1] // w, best[2] // w, best[3] // w)
    # Limitar luminosidad para garantizar contraste con texto blanco
    h, s, v, _ = color.getHsv()
    if v > 115:
        v = 95
    elif v < 28:
        v = 34
    if s > 180:
        s = 165
    return QColor.fromHsv(h if h >= 0 else 0, s, v)


def dominant_color_from_bytes(data: Optional[bytes]) -> QColor:
    if not data:
        return QColor(_DEFAULT_BG)
    img = QImage()
    if not img.loadFromData(data):
        return QColor(_DEFAULT_BG)
    return dominant_color_from_image(img)


def ensure_notification_cover(key: str, data: Optional[bytes]) -> Optional[str]:
    """Devuelve ruta a una imagen JPEG en caché para usarla en notificaciones."""
    if key and ensure_thumbnail(key, data):
        return thumb_path(key)
    if data:
        fallback = os.path.join(covers_dir(), "_current_notif.jpg")
        img = QImage()
        if img.loadFromData(data) and not img.isNull():
            img = img.scaled(
                256, 256,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            if img.save(fallback, "JPG", 88):
                return fallback
    return None
