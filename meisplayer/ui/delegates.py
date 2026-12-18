"""Delegates de lista de canciones (con botón '...') y cuadrícula de álbumes/playlists/artistas."""

import os
from typing import Callable, Dict, Optional

from PySide6.QtCore import QEvent, QModelIndex, QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPixmap,
)
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

from meisplayer.library.covers import load_thumb_image
from meisplayer.ui.icons import theme_color
from meisplayer.ui.strings import t

TRACK_ROLE = Qt.ItemDataRole.UserRole
ACTIVE_ROLE = Qt.ItemDataRole.UserRole + 1
ALBUM_ROLE = Qt.ItemDataRole.UserRole + 2
ARTIST_ROLE = Qt.ItemDataRole.UserRole + 3
PLAYLIST_ROLE = Qt.ItemDataRole.UserRole + 4


def _fmt_dur(seconds: float) -> str:
    s = int(max(0, seconds))
    return f"{s // 60}:{s % 60:02d}"


def _draw_heart(painter: QPainter, rect: QRectF, color: QColor) -> None:
    """Dibuja un corazón vectorial bien proporcionado (misma geometría que icons.py)."""
    side = min(rect.width(), rect.height()) * 0.54
    left = rect.center().x() - side / 2.0
    top = rect.center().y() - side / 2.0

    def pt(nx: float, ny: float) -> QPointF:
        return QPointF(left + (nx / 24.0) * side, top + (ny / 24.0) * side)

    path = QPainterPath()
    path.moveTo(pt(12.0, 21.0))
    path.cubicTo(pt(4.5, 15.2), pt(2.2, 10.6), pt(2.6, 7.2))
    path.cubicTo(pt(3.0, 4.1), pt(5.6, 2.4), pt(8.4, 2.8))
    path.cubicTo(pt(10.3, 3.1), pt(11.4, 4.4), pt(12.0, 5.7))
    path.cubicTo(pt(12.6, 4.4), pt(13.7, 3.1), pt(15.6, 2.8))
    path.cubicTo(pt(18.4, 2.4), pt(21.0, 4.1), pt(21.4, 7.2))
    path.cubicTo(pt(21.8, 10.6), pt(19.5, 15.2), pt(12.0, 21.0))
    path.closeSubpath()

    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawPath(path)
    painter.restore()


def _draw_music_note(painter: QPainter, rect: QRectF, color: QColor) -> None:
    """Dibuja un icono vectorial de nota musical (sin emojis ni glifos de fuente)."""
    cx = rect.center().x()
    cy = rect.center().y()
    s = min(rect.width(), rect.height()) * 0.24
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawEllipse(QRectF(cx - s * 1.15, cy + s * 0.45, s * 0.85, s * 0.62))
    painter.drawEllipse(QRectF(cx + s * 0.25, cy + s * 0.22, s * 0.85, s * 0.62))
    pen = painter.pen()
    pen.setStyle(Qt.PenStyle.SolidLine)
    pen.setColor(color)
    pen.setWidthF(max(2.0, s * 0.14))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.drawLine(QPointF(cx - s * 0.35, cy + s * 0.72), QPointF(cx - s * 0.35, cy - s * 0.95))
    painter.drawLine(QPointF(cx + s * 1.05, cy + s * 0.50), QPointF(cx + s * 1.05, cy - s * 1.15))
    painter.drawLine(QPointF(cx - s * 0.35, cy - s * 0.95), QPointF(cx + s * 1.05, cy - s * 1.15))
    painter.restore()


class CoverPixmapCache:
    """Caché en memoria de QPixmap (hilo UI) respaldada por miniaturas y portadas locales."""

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

    def get_file(self, path: str) -> Optional[QPixmap]:
        if not path or not os.path.isfile(path):
            return None
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            mtime = 0.0
        cache_key = f"file:{path}:{mtime}"
        pm = self._cache.get(cache_key)
        if pm is not None:
            return pm
        loaded = QPixmap(path)
        if loaded.isNull():
            return None
        if len(self._cache) >= self._max:
            self._cache.clear()
        self._cache[cache_key] = loaded
        return loaded

    def invalidate(self, key: str) -> None:
        self._cache.pop(key, None)


class LibraryTrackDelegate(QStyledItemDelegate):
    ROW_HEIGHT = 64
    MORE_BTN_SIZE = 28
    COMPACT_WIDTH_THRESHOLD = 680

    def __init__(
        self,
        cache: CoverPixmapCache,
        request_thumb: Callable[[str, str], None],
        parent=None,
        on_more_clicked: Optional[Callable[[QModelIndex, QPoint], None]] = None,
        show_index: bool = True,
    ):
        super().__init__(parent)
        self._cache = cache
        self._request_thumb = request_thumb
        self._on_more_clicked = on_more_clicked
        self._show_index = show_index

    @classmethod
    def more_button_rect(cls, row_rect: QRectF) -> QRectF:
        size = float(cls.MORE_BTN_SIZE)
        return QRectF(
            row_rect.right() - size - 8.0,
            row_rect.center().y() - size / 2.0,
            size,
            size,
        )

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
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if hovered or selected or is_active:
            bg_c = QColor(theme_color("hover", "#2d2238"))
            bg_c.setAlpha(155 if (hovered or selected) else 95)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(bg_c)
            painter.drawRoundedRect(row_rect, 8, 8)
        else:
            # Separador sutil inferior estilo Aideo
            sep_c = QColor(theme_color("outline", "#3a2e46"))
            sep_c.setAlpha(65)
            painter.setPen(sep_c)
            painter.drawLine(
                QPointF(row_rect.left() + 10, row_rect.bottom()),
                QPointF(row_rect.right() - 10, row_rect.bottom()),
            )

        if self._show_index:
            num_rect = QRectF(row_rect.left() + 6, row_rect.top(), 28, row_rect.height())
            if is_active:
                # Triángulo de reproducción activo estilo Aideo
                cx = num_rect.right() - 8.0
                cy = num_rect.center().y()
                tri = QPainterPath()
                tri.moveTo(cx - 4.0, cy - 5.0)
                tri.lineTo(cx - 4.0, cy + 5.0)
                tri.lineTo(cx + 4.5, cy)
                tri.closeSubpath()
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(theme_color("accent", "#e879b9")))
                painter.drawPath(tri)
            else:
                num_font = QFont("Segoe UI", 9)
                painter.setFont(num_font)
                painter.setPen(QColor(theme_color("secondary", "#b0a4bd")))
                painter.drawText(
                    num_rect.toRect(),
                    int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight),
                    str(index.row() + 1),
                )
            cover_left = row_rect.left() + 42
        else:
            cover_left = row_rect.left() + 10

        cover_rect = QRectF(cover_left, row_rect.top() + 8, 44, 44)
        cover_key = track.cover_key or (f"yt_{track.ytmusic_id}" if track.ytmusic_id else "")
        pm = self._cache.get(cover_key) if cover_key else None
        if pm is None:
            if track.is_local and cover_key:
                self._request_thumb(track.path, cover_key)
            elif cover_key:
                remote_url = track.cover_url or (
                    f"https://i.ytimg.com/vi/{track.ytmusic_id}/hqdefault.jpg"
                    if track.ytmusic_id
                    else ""
                )
                if remote_url:
                    self._request_thumb(remote_url, cover_key)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme_color("field", "#281f33")))
            painter.drawRoundedRect(cover_rect, 7, 7)
            _draw_music_note(painter, cover_rect, QColor(theme_color("secondary", "#b0a4bd")))
        else:
            path = QPainterPath()
            path.addRoundedRect(cover_rect, 7, 7)
            painter.setClipPath(path)
            painter.drawPixmap(cover_rect.toRect(), pm)
            painter.setClipping(False)

        more_rect = self.more_button_rect(row_rect)
        compact = row_rect.width() <= self.COMPACT_WIDTH_THRESHOLD
        show_more = hovered or selected or compact

        dur_w = 50
        dur_left = more_rect.left() - dur_w - 8

        # Badge de formato de audio estilo Aideo (MP3 / FLAC / M4A / YT) en filas anchas
        show_badge = row_rect.width() > 540
        badge_w = 46 if show_badge else 0
        badge_gap = 12 if show_badge else 0
        badge_left = dur_left - badge_w - badge_gap

        text_left = cover_rect.right() + 14
        text_right = (badge_left - 10) if show_badge else (dur_left - 8)
        text_w = max(40, int(text_right - text_left))

        title_font = QFont("Segoe UI", 10, QFont.Weight.Bold)
        painter.setFont(title_font)
        painter.setPen(
            QColor(
                theme_color("accent", "#e879b9")
                if is_active
                else theme_color("foreground", "#f5f5f5")
            )
        )
        title = QFontMetrics(title_font).elidedText(track.title, Qt.TextElideMode.ElideRight, text_w)
        painter.drawText(
            QRect(int(text_left), int(row_rect.top() + 9), text_w, 22),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            title,
        )

        sub_parts = [p for p in (track.artist or track.album_artist, track.album) if p]
        sub_text = " · ".join(sub_parts)
        sub_font = QFont("Segoe UI", 8.5)
        painter.setFont(sub_font)
        painter.setPen(QColor(theme_color("secondary", "#b0a4bd")))
        sub = QFontMetrics(sub_font).elidedText(sub_text, Qt.TextElideMode.ElideRight, text_w)
        painter.drawText(
            QRect(int(text_left), int(row_rect.top() + 32), text_w, 18),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            sub,
        )

        if show_badge:
            fmt_label = (
                "YT"
                if track.is_streaming
                else (os.path.splitext(track.path)[1].lstrip(".").upper()[:4] or "AUDIO")
            )
            badge_rect = QRectF(badge_left, row_rect.center().y() - 10, badge_w, 20)
            b_bg = QColor(theme_color("accent", "#e879b9"))
            b_bg.setAlpha(34)
            b_border = QColor(theme_color("accent", "#e879b9"))
            b_border.setAlpha(90)
            painter.setPen(b_border)
            painter.setBrush(b_bg)
            painter.drawRoundedRect(badge_rect, 5, 5)
            badge_font = QFont("Segoe UI", 7, QFont.Weight.Bold)
            painter.setFont(badge_font)
            painter.setPen(QColor(theme_color("accent", "#e879b9")))
            painter.drawText(badge_rect.toRect(), Qt.AlignmentFlag.AlignCenter, fmt_label)

        if track.duration_s:
            painter.setFont(QFont("Segoe UI", 8.5))
            painter.setPen(QColor(theme_color("secondary", "#b0a4bd")))
            painter.drawText(
                QRect(int(dur_left), int(row_rect.top() + 18), dur_w, 22),
                int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight),
                _fmt_dur(track.duration_s),
            )

        if show_more:
            btn_bg = QColor(theme_color("surface", theme_color("field", "#281f33")))
            btn_bg.setAlpha(155 if hovered else 95)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(btn_bg)
            painter.drawEllipse(more_rect)
            dot_color = QColor(
                theme_color("foreground", "#f5f5f5")
                if hovered
                else theme_color("secondary", "#b0a4bd")
            )
            painter.setBrush(dot_color)
            cy = more_rect.center().y()
            cx = more_rect.center().x()
            r = 1.6
            for dx in (-5.2, 0.0, 5.2):
                painter.drawEllipse(QPointF(cx + dx, cy), r, r)

        painter.restore()

    def editorEvent(self, event, model, option, index):
        if (
            self._on_more_clicked is not None
            and event.type() == QEvent.Type.MouseButtonRelease
            and event.button() == Qt.MouseButton.LeftButton
        ):
            row_rect = QRectF(option.rect.adjusted(3, 2, -3, -2))
            more_rect = self.more_button_rect(row_rect)
            if more_rect.contains(event.position()):
                view = self.parent()
                if view is not None and hasattr(view, "viewport"):
                    anchor = view.viewport().mapToGlobal(
                        QPoint(int(more_rect.left()), int(more_rect.bottom()))
                    )
                else:
                    anchor = event.globalPosition().toPoint()
                self._on_more_clicked(index, anchor)
                return True
        return super().editorEvent(event, model, option, index)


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
        playlist = index.data(PLAYLIST_ROLE)
        album = index.data(ALBUM_ROLE)
        if playlist is None and album is None:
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

        if playlist is not None:
            self._paint_playlist_cover(painter, img_rect, playlist)
            title_raw = playlist.name
            count = playlist.track_count
            sub_raw = f"Playlist · {count} canción" if count == 1 else f"Playlist · {count} canciones"
        else:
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
            title_raw = album.title or t("unknown_album")
            sub_raw = album.artist or t("unknown_artist")

        text_w = int(card.width() - 12)
        title_font = QFont("Segoe UI", 9, QFont.Weight.Bold)
        painter.setFont(title_font)
        painter.setPen(QColor(theme_color("foreground", "#f5f5f5")))
        title = QFontMetrics(title_font).elidedText(title_raw, Qt.TextElideMode.ElideRight, text_w)
        painter.drawText(
            QRect(int(card.left() + 6), int(img_rect.bottom() + 6), text_w, 18),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            title,
        )

        art_font = QFont("Segoe UI", 8)
        painter.setFont(art_font)
        painter.setPen(QColor(theme_color("secondary", "#b0a4bd")))
        sub = QFontMetrics(art_font).elidedText(sub_raw, Qt.TextElideMode.ElideRight, text_w)
        painter.drawText(
            QRect(int(card.left() + 6), int(img_rect.bottom() + 24), text_w, 16),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            sub,
        )
        painter.restore()

    def _paint_playlist_cover(self, painter: QPainter, img_rect: QRectF, playlist) -> None:
        pm = self._cache.get_file(playlist.cover_path) if playlist.cover_path else None
        if pm is None and not playlist.is_favorites and playlist.tracks:
            first = playlist.tracks[0]
            if first.cover_key:
                pm = self._cache.get(first.cover_key)
                if pm is None and first.is_local:
                    self._request_thumb(first.path, first.cover_key)

        if pm is not None:
            path = QPainterPath()
            path.addRoundedRect(img_rect, 6, 6)
            painter.setClipPath(path)
            painter.drawPixmap(img_rect.toRect(), pm)
            painter.setClipping(False)
            if playlist.is_favorites:
                badge = QRectF(img_rect.right() - 34, img_rect.bottom() - 34, 28, 28)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(0, 0, 0, 150))
                painter.drawEllipse(badge)
                _draw_heart(painter, badge, QColor(theme_color("accent", "#e879b9")))
            return

        if playlist.is_favorites:
            accent = QColor(theme_color("accent", "#e879b9"))
            grad = QLinearGradient(img_rect.topLeft(), img_rect.bottomRight())
            grad.setColorAt(0.0, accent.lighter(115))
            grad.setColorAt(1.0, accent.darker(165))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(grad)
            painter.drawRoundedRect(img_rect, 6, 6)
            _draw_heart(painter, img_rect, QColor(theme_color("accent_foreground", "#ffffff")))
            return

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme_color("field", "#281f33")))
        painter.drawRoundedRect(img_rect, 6, 6)
        _draw_music_note(painter, img_rect, QColor(theme_color("accent", "#e879b9")))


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
        painter.drawText(
            QRect(int(card.left() + 6), int(img_rect.bottom() + 6), text_w, 18),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            name,
        )

        sub_font = QFont("Segoe UI", 8)
        painter.setFont(sub_font)
        painter.setPen(QColor(theme_color("secondary", "#b0a4bd")))
        summary = t("artist_summary", albums=len(artist.albums), tracks=artist.track_count)
        sub = QFontMetrics(sub_font).elidedText(summary, Qt.TextElideMode.ElideRight, text_w)
        painter.drawText(
            QRect(int(card.left() + 6), int(img_rect.bottom() + 24), text_w, 16),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            sub,
        )
        painter.restore()