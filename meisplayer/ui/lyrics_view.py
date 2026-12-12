"""Vista de letras sincronizadas con fondo del color mayoritario de la carátula."""

import os
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from meisplayer.library.covers import dominant_color_from_bytes
from meisplayer.lyrics import LrcDocument, LrcLine, find_active_index, parse_lrc, parse_lrc_bytes
from meisplayer.ui.strings import t

_TIME_ROLE = Qt.ItemDataRole.UserRole


def _read_embedded_lyrics(audio_path: str) -> Optional[LrcDocument]:
    """Lee letras incrustadas (SYLT/USLT, Vorbis LYRICS, MP4 ©lyr) en solo lectura."""
    try:
        import mutagen

        audio = mutagen.File(audio_path)
        if audio is None or audio.tags is None:
            return None
        tags = audio.tags
        if hasattr(tags, "getall"):
            sylts = tags.getall("SYLT")
            if sylts:
                lines = [
                    LrcLine(time_ms=int(ms), text=str(txt).strip())
                    for txt, ms in sylts[0].text
                ]
                lines.sort(key=lambda l: l.time_ms)
                return LrcDocument(lines=lines)
            uslts = tags.getall("USLT")
            if uslts and getattr(uslts[0], "text", ""):
                return parse_lrc(str(uslts[0].text))
        if "\xa9lyr" in tags and tags["\xa9lyr"]:
            return parse_lrc(str(tags["\xa9lyr"][0]))
        for key in ("syncedlyrics", "lyrics", "unsyncedlyrics"):
            if key in tags and tags[key]:
                val = tags[key]
                return parse_lrc(str(val[0] if isinstance(val, list) else val))
    except Exception:
        return None
    return None


def discover_lyrics(audio_path: str) -> Optional[LrcDocument]:
    """Busca letra local: .lrc junto al audio → etiquetas embebidas → .txt."""
    if not audio_path:
        return None
    base = os.path.splitext(audio_path)[0]
    for ext in (".lrc", ".LRC"):
        lrc_path = base + ext
        if os.path.isfile(lrc_path):
            try:
                with open(lrc_path, "rb") as f:
                    doc = parse_lrc_bytes(f.read())
                if doc.is_synced or doc.unsynced:
                    return doc
            except OSError:
                pass
    embedded = _read_embedded_lyrics(audio_path)
    if embedded and (embedded.is_synced or embedded.unsynced):
        return embedded
    txt_path = base + ".txt"
    if os.path.isfile(txt_path):
        try:
            with open(txt_path, "rb") as f:
                doc = parse_lrc_bytes(f.read())
            if doc.is_synced or doc.unsynced:
                return doc
        except OSError:
            pass
    return None


class LyricsView(QWidget):
    seek_requested = Signal(int)
    close_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._bg_color = QColor(34, 24, 46)
        self._doc = LrcDocument()
        self._active_row = -1
        self._track_path = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 22)
        root.setSpacing(14)

        # Cabecera: carátula + título/artista + botones
        header = QHBoxLayout()
        header.setSpacing(14)
        self.cover = QLabel()
        self.cover.setFixedSize(60, 60)
        header.addWidget(self.cover)

        meta = QVBoxLayout()
        meta.setSpacing(2)
        self.lbl_title = QLabel()
        self.lbl_title.setStyleSheet("color: #ffffff; font-size: 17px; font-weight: bold; background: transparent;")
        self.lbl_artist = QLabel()
        self.lbl_artist.setStyleSheet("color: rgba(255,255,255,0.72); font-size: 13px; background: transparent;")
        meta.addWidget(self.lbl_title)
        meta.addWidget(self.lbl_artist)
        header.addLayout(meta, 1)

        self.btn_open_lrc = QPushButton()
        self.btn_open_lrc.setStyleSheet(
            "QPushButton{background: rgba(255,255,255,0.14); color: #fff; border: none;"
            "border-radius: 8px; padding: 7px 14px; font-weight: bold;}"
            "QPushButton:hover{background: rgba(255,255,255,0.24);}"
        )
        self.btn_back = QPushButton()
        self.btn_back.setStyleSheet(
            "QPushButton{background: rgba(255,255,255,0.18); color: #fff; border: none;"
            "border-radius: 8px; padding: 7px 14px; font-weight: bold;}"
            "QPushButton:hover{background: rgba(255,255,255,0.3);}"
        )
        header.addWidget(self.btn_open_lrc)
        header.addWidget(self.btn_back)
        root.addLayout(header)

        self.lbl_note = QLabel()
        self.lbl_note.setStyleSheet("color: rgba(255,255,255,0.68); font-size: 12px; background: transparent;")
        self.lbl_note.setVisible(False)
        root.addWidget(self.lbl_note)

        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setFrameShape(QListWidget.Shape.NoFrame)
        self.list.setStyleSheet(
            "QListWidget{background: transparent; border: none; outline: none;}"
            "QListWidget::item{padding: 6px 4px; border: none; background: transparent;}"
            "QListWidget::item:selected{background: transparent;}"
        )
        root.addWidget(self.list, 1)

        self.btn_back.clicked.connect(self.close_requested)
        self.btn_open_lrc.clicked.connect(self._pick_lrc)
        self.list.itemClicked.connect(self._on_item_clicked)
        self.retranslate()

    def retranslate(self):
        self.btn_open_lrc.setText(t("open_lrc"))
        self.btn_back.setText(t("back"))

    def set_track(self, path: str, title: str, artist: str, cover_bytes: Optional[bytes]) -> None:
        self._track_path = path
        self.lbl_title.setText(title or t("nothing"))
        self.lbl_artist.setText(artist)
        self._bg_color = dominant_color_from_bytes(cover_bytes)
        self._set_rounded_cover(cover_bytes)
        doc = discover_lyrics(path)
        self._apply_document(doc or LrcDocument())
        self.update()

    def _set_rounded_cover(self, cover_bytes: Optional[bytes]) -> None:
        pix = QPixmap()
        if cover_bytes and pix.loadFromData(cover_bytes):
            scaled = pix.scaled(
                60, 60,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            out = QPixmap(60, 60)
            out.fill(Qt.GlobalColor.transparent)
            p = QPainter(out)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            path = QPainterPath()
            path.addRoundedRect(0, 0, 60, 60, 8, 8)
            p.setClipPath(path)
            p.drawPixmap(0, 0, scaled)
            p.end()
            self.cover.setPixmap(out)
        else:
            self.cover.clear()

    def _apply_document(self, doc: LrcDocument) -> None:
        self._doc = doc
        self._active_row = -1
        self.list.clear()

        base_font = QFont("Segoe UI", 18, QFont.Weight.DemiBold)
        dim_color = QColor(255, 255, 255, 130)
        bright_color = QColor(255, 255, 255, 230)

        if doc.is_synced:
            self.lbl_note.setVisible(False)
            for line in doc.lines:
                txt = line.text if line.text else "♪"
                item = QListWidgetItem(txt)
                item.setData(_TIME_ROLE, line.time_ms)
                item.setFont(base_font)
                item.setForeground(dim_color)
                self.list.addItem(item)
        elif doc.unsynced:
            self.lbl_note.setText(t("unsynced_note"))
            self.lbl_note.setVisible(True)
            for line in doc.unsynced:
                item = QListWidgetItem(line)
                item.setFont(base_font)
                item.setForeground(bright_color)
                self.list.addItem(item)
        else:
            self.lbl_note.setVisible(False)
            item = QListWidgetItem(t("no_lyrics"))
            item.setFont(QFont("Segoe UI", 16))
            item.setForeground(dim_color)
            self.list.addItem(item)

    def update_position(self, pos_ms: int) -> None:
        if not self._doc.is_synced:
            return
        idx = find_active_index(self._doc.times, pos_ms)
        if idx == self._active_row:
            return
        old = self._active_row
        self._active_row = idx

        if 0 <= old < self.list.count():
            it = self.list.item(old)
            it.setFont(QFont("Segoe UI", 18, QFont.Weight.DemiBold))
            it.setForeground(QColor(255, 255, 255, 125))
        if 0 <= idx < self.list.count():
            it = self.list.item(idx)
            it.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
            it.setForeground(QColor(255, 255, 255, 255))
            self.list.scrollToItem(it, QListWidget.ScrollHint.PositionAtCenter)

    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        ms = item.data(_TIME_ROLE)
        if isinstance(ms, int):
            self.seek_requested.emit(ms)

    def _pick_lrc(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, t("pick_lrc"), "", "Lyrics (*.lrc *.txt)"
        )
        if not path:
            return
        try:
            with open(path, "rb") as f:
                self._apply_document(parse_lrc_bytes(f.read()))
        except OSError:
            pass

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0.0, self._bg_color.lighter(112))
        grad.setColorAt(1.0, self._bg_color.darker(135))
        p.fillRect(self.rect(), grad)
