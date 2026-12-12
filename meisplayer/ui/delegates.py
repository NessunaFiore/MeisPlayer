"""Delegates de lista de canciones (estilo Inicio) y cuadrícula de álbumes."""

from typing import Callable, Dict, Optional

from PySide6.QtCore import QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

from meisplayer.library.covers import load_thumb_image
from meisplayer.ui.icons import theme_color
from meisplayer.ui.strings import t

TRACK_ROLE = Qt.ItemDataRole.UserRole
ACTIVE_ROLE = Qt.ItemDataRole.UserRole + 1
ALBUM_ROLE = Qt.ItemDataRole.UserRole + 2
ARTIST_ROLE = Qt.ItemDataRole.UserRole + 3


def _fmt_dur(seconds: float) -> str:
    s = int(max(0, seconds))
    return f"{s // 60}:{s % 60:02d}"


class CoverPixmapCache:
    """Caché en memoria de QPixmap (hilo UI) respaldada por miniaturas en disco."""

    def __init__(self, max_entries: int = 400):
        self._cache: Dict[str, QPixmap] = {}
        self._max = max_entries

    def get(self, key: str) -> Optional[QPixmap]:
        if not key:
            return None
        pm = self._cache.get(key)
        if pm is not None:
            return pm
        img = load_thumb_image(key)
        if img is None:
            return None
        if len(self._cache) >= self._max:
            self._cache.clear()
        pm = QPixmap.fromImage(img)
        self._cache[key] = pm
        return pm

    def invalidate(self, key: str) -> None:
        self._cache.pop(key, None)


class LibraryTrackDelegate(QStyledItemDelegate):
    ROW_HEIGHT = 64

    def __init__(self, cache: CoverPixmapCache, request_thumb: Callable[[str, str], None], parent=None):
        super().__init__(parent)
        self._cache = cache
        self._request_thumb = request_thumb

    def sizeHint(self, option, index):
        return QSize(option.rect.width() if index.isValid() else 0, self.ROW_HEIGHT)

    def paint(self, painter, option, index):
        track = index.data(TRACK_ROLE)
        if track is None:
            return
        is_active = bool(index.data(ACTIVE_ROLE))
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)

        row_rect = QRectF(option.rect.adjusted(3, 2, -3, -2))
        bg = theme_color("hover", "#2d2238") if (hovered or selected) else theme_color("background", "#1c1524")
        border = theme_color("accent", "#e879b9") if is_active else (
            theme_color("outline", "#3a2e46") if hovered else bg
        )

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor(border))
        painter.setBrush(QColor(bg))
        painter.drawRoundedRect(row_rect, 6, 6)

        cover_rect = QRectF(row_rect.left() + 10, row_rect.top() + 6, 48, 48)
        pm = self._cache.get(track.cover_key)
        if pm is None:
            self._request_thumb(track.path, track.cover_key)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme_color("field", "#281f33")))
            painter.drawRoundedRect(cover_rect, 4, 4)
        else:
            path = QPainterPath()
            path.addRoundedRect(cover_rect, 4, 4)
            painter.setClipPath(path)
            painter.drawPixmap(cover_rect.toRect(), pm)
            painter.setClipping(False)

        dur_w = 52
        dur_left = row_rect.right() - dur_w - 14
        text_left = cover_rect.right() + 12
        text_w = max(40, int(dur_left - text_left - 8))

        title_font = QFont("Segoe UI", 10, QFont.Weight.Bold)
        painter.setFont(title_font)
        painter.setPen(QColor(theme_color("accent", "#e879b9") if is_active else theme_color("foreground", "#f5f5f5")))
        title = QFontMetrics(title_font).elidedText(track.title, Qt.TextElideMode.ElideRight, text_w)
        painter.drawText(QRect(int(text_left), int(row_rect.top() + 8), text_w, 22),
                         int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), title)

        sub_parts = [p for p in (track.artist or track.album_artist, track.album) if p]
        sub_text = " · ".join(sub_parts)
        sub_font = QFont("Segoe UI", 8)
        painter.setFont(sub_font)
        painter.setPen(QColor(theme_color("secondary", "#b0a4bd")))
        sub = QFontMetrics(sub_font).elidedText(sub_text, Qt.TextElideMode.ElideRight, text_w)
        painter.drawText(QRect(int(text_left), int(row_rect.top() + 32), text_w, 18),
                         int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), sub)

        if track.duration_s:
            painter.drawText(QRect(int(dur_left), int(row_rect.top() + 18), dur_w, 22),
                             int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight),
                             _fmt_dur(track.duration_s))

        painter.restore()


class AlbumGridDelegate(QStyledItemDelegate):
    CARD_W = 166
    CARD_H = 212

    def __init__(self, cache: CoverPixmapCache, request_thumb: Callable[[str, str], None], parent=None):
        super().__init__(parent)
        self._cache = cache
        self._request_thumb = request_thumb

    def sizeHint(self, option, index):
        return QSize(self.CARD_W, self.CARD_H)

    def paint(self, painter, option, index):
        album = index.data(ALBUM_ROLE)
        if album is None:
            return
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        card = QRectF(option.rect.adjusted(6, 6, -6, -6))

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if hovered:
            painter.setPen(QColor(theme_color("outline", "#3a2e46")))
            painter.setBrush(QColor(theme_color("hover", "#2d2238")))
            painter.drawRoundedRect(card, 8, 8)

        img_side = int(card.width() - 12)
        img_rect = QRectF(card.left() + 6, card.top() + 6, img_side, img_side)
        pm = self._cache.get(album.cover_key)
        if pm is None and album.tracks:
            self._request_thumb(album.tracks[0].path, album.cover_key)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme_color("field", "#281f33")))
            painter.drawRoundedRect(img_rect, 6, 6)
        elif pm is not None:
            path = QPainterPath()
            path.addRoundedRect(img_rect, 6, 6)
            painter.setClipPath(path)
            painter.drawPixmap(img_rect.toRect(), pm)
            painter.setClipping(False)

        text_w = int(card.width() - 12)
        title_font = QFont("Segoe UI", 9, QFont.Weight.Bold)
        painter.setFont(title_font)
        painter.setPen(QColor(theme_color("foreground", "#f5f5f5")))
        title = QFontMetrics(title_font).elidedText(
            album.title or t("unknown_album"), Qt.TextElideMode.ElideRight, text_w
        )
        painter.drawText(QRect(int(card.left() + 6), int(img_rect.bottom() + 6), text_w, 18),
                         int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), title)

        art_font = QFont("Segoe UI", 8)
        painter.setFont(art_font)
        painter.setPen(QColor(theme_color("secondary", "#b0a4bd")))
        art = QFontMetrics(art_font).elidedText(
            album.artist or t("unknown_artist"), Qt.TextElideMode.ElideRight, text_w
        )
        painter.drawText(QRect(int(card.left() + 6), int(img_rect.bottom() + 24), text_w, 16),
                         int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), art)
        painter.restore()


class ArtistGridDelegate(QStyledItemDelegate):
    CARD_W = 166
    CARD_H = 212

    def __init__(self, cache: CoverPixmapCache, request_thumb: Callable[[str, str], None], parent=None):
        super().__init__(parent)
        self._cache = cache
        self._request_thumb = request_thumb

    def sizeHint(self, option, index):
        return QSize(self.CARD_W, self.CARD_H)

    def paint(self, painter, option, index):
        artist = index.data(ARTIST_ROLE)
        if artist is None:
            return
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        card = QRectF(option.rect.adjusted(6, 6, -6, -6))

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if hovered:
            painter.setPen(QColor(theme_color("outline", "#3a2e46")))
            painter.setBrush(QColor(theme_color("hover", "#2d2238")))
            painter.drawRoundedRect(card, 8, 8)

        img_side = int(card.width() - 12)
        img_rect = QRectF(card.left() + 6, card.top() + 6, img_side, img_side)
        pm = self._cache.get(artist.cover_key)
        tracks = artist.tracks
        if pm is None and tracks:
            self._request_thumb(tracks[0].path, artist.cover_key)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme_color("field", "#281f33")))
            painter.drawRoundedRect(img_rect, 6, 6)
        elif pm is not None:
            path = QPainterPath()
            path.addRoundedRect(img_rect, 6, 6)
            painter.setClipPath(path)
            painter.drawPixmap(img_rect.toRect(), pm)
            painter.setClipping(False)

        text_w = int(card.width() - 12)
        title_font = QFont("Segoe UI", 9, QFont.Weight.Bold)
        painter.setFont(title_font)
        painter.setPen(QColor(theme_color("foreground", "#f5f5f5")))
        name = QFontMetrics(title_font).elidedText(
            artist.name or t("unknown_artist"), Qt.TextElideMode.ElideRight, text_w
        )
        painter.drawText(QRect(int(card.left() + 6), int(img_rect.bottom() + 6), text_w, 18),
                         int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), name)

        sub_font = QFont("Segoe UI", 8)
        painter.setFont(sub_font)
        painter.setPen(QColor(theme_color("secondary", "#b0a4bd")))
        summary = t("artist_summary", albums=len(artist.albums), tracks=artist.track_count)
        sub = QFontMetrics(sub_font).elidedText(summary, Qt.TextElideMode.ElideRight, text_w)
        painter.drawText(QRect(int(card.left() + 6), int(img_rect.bottom() + 24), text_w, 16),
                         int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), sub)
        painter.restore()
