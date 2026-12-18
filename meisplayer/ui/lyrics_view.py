"""Vista de letras sincronizadas (F6 / H9):
- Fondo del color mayoritario de la carátula + portada y título arriba.
- Resaltado por línea y palabra a palabra (LRC mejorado / karaoke).
- Click en una línea -> seek.
- Ajuste de sincronía en vivo (-/+ 100 ms) y guardado con copia .bak.
- Descubrimiento local + carpeta opcional + LRCLIB opt-in (desactivado por defecto).
- Drag & drop de archivos .lrc/.txt.
"""

import os
import threading
from typing import Optional

from PySide6.QtCore import QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPixmap,
    QShortcut,
    QStandardItem,
    QStandardItemModel,
    QTextDocument,
    QTextOption,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListView,
    QMessageBox,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)

from meisplayer.library.covers import dominant_color_from_bytes
from meisplayer.lyrics import (
    LrcDocument,
    LrcLine,
    LyricsResult,
    discover_local_lyrics,
    fetch_lrclib_lyrics,
    find_active_index,
    parse_lrc_bytes,
    save_lrc_offset,
)
from meisplayer.ui.strings import t

_TIME_ROLE = Qt.ItemDataRole.UserRole
_LINE_ROLE = Qt.ItemDataRole.UserRole + 1
_ACTIVE_ROLE = Qt.ItemDataRole.UserRole + 2
_WORD_IDX_ROLE = Qt.ItemDataRole.UserRole + 3


def _escape_html(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


class _LyricsDelegate(QStyledItemDelegate):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.font_size = 18
        self.align = Qt.AlignmentFlag.AlignLeft
        self.dim_alpha = 120  # 0..255 para líneas inactivas

    def _build_text_doc(self, text: str, line: Optional[LrcLine], active: bool, word_idx: int, width: int) -> QTextDocument:
        doc = QTextDocument()
        doc.setDocumentMargin(4)
        opt = QTextOption(self.align | Qt.AlignmentFlag.AlignVCenter)
        opt.setWrapMode(QTextOption.WrapMode.WordWrap)
        doc.setDefaultTextOption(opt)
        size = self.font_size + (4 if active else 0)
        font = QFont("Segoe UI", size, QFont.Weight.Bold if active else QFont.Weight.DemiBold)
        doc.setDefaultFont(font)
        doc.setTextWidth(max(80, width - 12))

        if active and line is not None and line.words:
            parts = []
            for i, w in enumerate(line.words):
                alpha = "1.0" if i <= word_idx else "0.45"
                parts.append(f'<span style="color: rgba(255,255,255,{alpha});">{_escape_html(w.text)}</span>')
            doc.setHtml("".join(parts))
        else:
            alpha = 255 if active else self.dim_alpha
            doc.setHtml(
                f'<span style="color: rgba(255,255,255,{alpha / 255.0:.2f});">{_escape_html(text)}</span>'
            )
        return doc

    def sizeHint(self, option, index):
        w = max(120, option.rect.width() or 500)
        text = index.data(Qt.ItemDataRole.DisplayRole) or ""
        line = index.data(_LINE_ROLE)
        active = bool(index.data(_ACTIVE_ROLE))
        word_idx = int(index.data(_WORD_IDX_ROLE) or -1)
        doc = self._build_text_doc(text, line, active, word_idx, w)
        return QSize(w, int(doc.size().height()) + 10)

    def paint(self, painter, option, index):
        text = index.data(Qt.ItemDataRole.DisplayRole) or ""
        line = index.data(_LINE_ROLE)
        active = bool(index.data(_ACTIVE_ROLE))
        word_idx = int(index.data(_WORD_IDX_ROLE) or -1)

        painter.save()
        if option.state & QStyle.StateFlag.State_MouseOver:
            painter.fillRect(option.rect, QColor(255, 255, 255, 18))
        doc = self._build_text_doc(text, line, active, word_idx, option.rect.width())
        painter.translate(option.rect.left() + 6, option.rect.top() + 5)
        doc.drawContents(painter, QRectF(0, 0, option.rect.width() - 12, option.rect.height()))
        painter.restore()


class LyricsView(QWidget):
    seek_requested = Signal(int)
    close_requested = Signal()
    active_line_changed = Signal(str)
    _online_result = Signal(str, object)  # track_path, LyricsResult|None

    def __init__(self, parent=None, store=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self._store = store
        self._transparent_bg = False
        self._bg_color = QColor(34, 24, 46)
        self._doc = LrcDocument()
        self._lrc_path: Optional[str] = None
        self._active_row = -1
        self._active_word_idx = -1
        self._live_offset_ms = 0
        self._track_path = ""
        self._track_artist = ""
        self._track_title = ""
        self._track_duration_s = 0.0

        self._delegate = _LyricsDelegate(self)
        self._load_prefs()
        self._build_ui()
        self._online_result.connect(self._on_online_result, Qt.ConnectionType.QueuedConnection)
        self.retranslate()

    def _load_prefs(self):
        if self._store is None:
            return
        self._delegate.font_size = int(self._store.get("lyrics_font_size", 18))
        align_str = self._store.get("lyrics_align", "left")
        self._delegate.align = Qt.AlignmentFlag.AlignHCenter if align_str == "center" else Qt.AlignmentFlag.AlignLeft
        self._delegate.dim_alpha = int(self._store.get("lyrics_dim", 120))

    def _save_pref(self, key: str, value):
        if self._store is not None:
            self._store.set(key, value)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 0, 28, 6)
        root.setSpacing(4)

        # Cabecera: carátula + título/artista + botones principales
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
        self.lbl_artist.setStyleSheet("color: rgba(255,255,255,0.75); font-size: 13px; background: transparent;")
        meta.addWidget(self.lbl_title)
        meta.addWidget(self.lbl_artist)
        header.addLayout(meta, 1)
        # La portada y el título se muestran en el reproductor (modo letra): se ocultan aquí
        self.cover.setVisible(False)
        self.lbl_title.setVisible(False)
        self.lbl_artist.setVisible(False)

        for w_ in (self.cover, self.lbl_title, self.lbl_artist):
            w_.setParent(self)
            w_.hide()

        self.btn_open_lrc = QPushButton()
        self.btn_search_online = QPushButton()
        # El botón 'Volver' se eliminó: se sale de letras con el icono de letra o la portada
        self.btn_back = QPushButton(self)
        self.btn_back.hide()

        # Barra de herramientas de letras (fuente, alineación, atenuación, offset, carpeta, opt-in)
        tools = QHBoxLayout()
        tools.setSpacing(6)
        tools.setContentsMargins(0, 0, 0, 0)
        small_pill = (
            "QPushButton{background: rgba(255,255,255,0.10); color: #fff; border: none;"
            "border-radius: 5px; padding: 3px 7px; font-size: 11px;}"
            "QPushButton:hover{background: rgba(255,255,255,0.20);}"
            "QPushButton:disabled{color: rgba(255,255,255,0.3);}"
        )
        self.btn_font_down = QPushButton("A-")
        self.btn_font_up = QPushButton("A+")
        self.btn_align = QPushButton()
        self.btn_dim = QPushButton()
        self.btn_offset_minus = QPushButton("-100ms")
        self.lbl_offset = QLabel("0 ms")
        self.lbl_offset.setStyleSheet("color: rgba(255,255,255,0.85); font-size: 11px; background: transparent;")
        self.btn_offset_plus = QPushButton("+100ms")
        self.btn_save_offset = QPushButton()
        self.btn_lyrics_folder = QPushButton()
        self.chk_online = QCheckBox()
        self.chk_online.setStyleSheet("color: rgba(255,255,255,0.85); font-size: 11px; background: transparent;")
        if self._store is not None:
            self.chk_online.setChecked(bool(self._store.get("lyrics_online_enabled", False)))

        for b in (
            self.btn_open_lrc, self.btn_search_online,
            self.btn_font_down, self.btn_font_up, self.btn_align, self.btn_dim,
            self.btn_offset_minus, self.btn_offset_plus, self.btn_save_offset, self.btn_lyrics_folder,
        ):
            b.setStyleSheet(small_pill)
        self.btn_save_offset.setEnabled(False)

        for w in (
            self.btn_open_lrc, self.btn_search_online,
            self.btn_font_down, self.btn_font_up, self.btn_align, self.btn_dim,
            self.btn_offset_minus, self.lbl_offset, self.btn_offset_plus, self.btn_save_offset,
            self.btn_lyrics_folder, self.chk_online,
        ):
            tools.addWidget(w)
        tools.addStretch(1)
        root.addLayout(tools)

        self.lbl_note = QLabel()
        self.lbl_note.setStyleSheet("color: rgba(255,255,255,0.75); font-size: 12px; background: transparent;")
        self.lbl_note.setVisible(False)
        root.addWidget(self.lbl_note)

        self.model = QStandardItemModel(self)
        self.list = QListView()
        self.list.setModel(self.model)
        self.list.setItemDelegate(self._delegate)
        self.list.setMouseTracking(True)
        self.list.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setFrameShape(QListView.Shape.NoFrame)
        self.list.setStyleSheet("QListView{background: transparent; border: none; outline: none;}")
        root.addWidget(self.list, 1)

        # Señales
        self.btn_back.clicked.connect(self.close_requested)
        self.btn_open_lrc.clicked.connect(self._pick_lrc)
        self.btn_search_online.clicked.connect(self.search_online_current)
        self.list.clicked.connect(self._on_item_clicked)

        self.btn_font_down.clicked.connect(lambda: self._change_font(-2))
        self.btn_font_up.clicked.connect(lambda: self._change_font(2))
        self.btn_align.clicked.connect(self._toggle_align)
        self.btn_dim.clicked.connect(self._cycle_dim)
        self.btn_offset_minus.clicked.connect(lambda: self.adjust_offset(-100))
        self.btn_offset_plus.clicked.connect(lambda: self.adjust_offset(100))
        self.btn_save_offset.clicked.connect(self._save_offset_to_file)
        self.btn_lyrics_folder.clicked.connect(self._pick_lyrics_folder)
        self.chk_online.toggled.connect(lambda v: self._save_pref("lyrics_online_enabled", bool(v)))

        QShortcut(QKeySequence("["), self, activated=lambda: self.adjust_offset(-100))
        QShortcut(QKeySequence("]"), self, activated=lambda: self.adjust_offset(100))

    def retranslate(self):
        self.btn_open_lrc.setText(t("open_lrc"))
        self.btn_search_online.setText(t("search_online"))
        self.btn_back.setText(t("back"))
        self.btn_save_offset.setText(t("save_offset"))
        self.btn_lyrics_folder.setText(t("lyrics_folder"))
        self.chk_online.setText(t("online_opt_in"))
        self.btn_dim.setText(t("dim_label"))
        self.btn_align.setText(
            t("align_center") if self._delegate.align == Qt.AlignmentFlag.AlignLeft else t("align_left")
        )

    def set_track(
        self,
        path: str,
        title: str,
        artist: str,
        cover_bytes: Optional[bytes],
        duration_s: float = 0.0,
    ) -> None:
        self._track_path = path
        self._track_title = title
        self._track_artist = artist
        self._track_duration_s = duration_s
        self._live_offset_ms = 0
        self.lbl_offset.setText("0 ms")
        self.lbl_title.setText(title or t("nothing"))
        self.lbl_artist.setText(artist)
        self._bg_color = dominant_color_from_bytes(cover_bytes)
        self._set_rounded_cover(cover_bytes)

        extra = self._store.get("lyrics_folder", "") if self._store is not None else ""
        res = discover_local_lyrics(path, artist=artist, title=title, extra_folder=extra)
        if res is not None:
            self._apply_result(res)
        else:
            self._apply_result(LyricsResult(doc=LrcDocument(), source="none"))
            if self.chk_online.isChecked() and title:
                self.search_online_current()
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

    def _apply_result(self, res: LyricsResult) -> None:
        self._doc = res.doc
        self._lrc_path = res.lrc_path
        self._active_row = -1
        self._active_word_idx = -1
        self.btn_save_offset.setEnabled(bool(self._lrc_path and self._live_offset_ms != 0))
        self.model.clear()

        if res.doc.is_synced:
            self.lbl_note.setVisible(False)
            for line in res.doc.lines:
                txt = line.text if line.text else "♪"
                it = QStandardItem(txt)
                it.setEditable(False)
                it.setData(line.time_ms, _TIME_ROLE)
                it.setData(line, _LINE_ROLE)
                it.setData(False, _ACTIVE_ROLE)
                it.setData(-1, _WORD_IDX_ROLE)
                self.model.appendRow(it)
        elif res.doc.unsynced:
            self.lbl_note.setText(t("unsynced_note"))
            self.lbl_note.setVisible(True)
            for line in res.doc.unsynced:
                it = QStandardItem(line)
                it.setEditable(False)
                self.model.appendRow(it)
        else:
            self.lbl_note.setVisible(False)
            it = QStandardItem(t("no_lyrics"))
            it.setEditable(False)
            self.model.appendRow(it)

    def update_position(self, pos_ms: int) -> None:
        if not self._doc.is_synced:
            return
        # Offset positivo adelanta la letra -> equivale a evaluar en pos + live_offset
        eff_ms = max(0, pos_ms + self._live_offset_ms)
        idx = find_active_index(self._doc.times, eff_ms)
        word_idx = -1
        if 0 <= idx < len(self._doc.lines):
            words = self._doc.lines[idx].words
            if words:
                word_idx = find_active_index([w.time_ms for w in words], eff_ms)

        if idx == self._active_row and word_idx == self._active_word_idx:
            return

        old_row = self._active_row
        self._active_row = idx
        self._active_word_idx = word_idx

        if 0 <= old_row < self.model.rowCount() and old_row != idx:
            old_it = self.model.item(old_row)
            old_it.setData(False, _ACTIVE_ROLE)
            old_it.setData(-1, _WORD_IDX_ROLE)
            self._emit_row(old_row)

        if 0 <= idx < self.model.rowCount():
            cur_it = self.model.item(idx)
            cur_it.setData(True, _ACTIVE_ROLE)
            cur_it.setData(word_idx, _WORD_IDX_ROLE)
            self._emit_row(idx)
            if old_row != idx:
                self.list.scrollTo(self.model.index(idx, 0), QListView.ScrollHint.PositionAtCenter)
                self.active_line_changed.emit(self._doc.lines[idx].text or "")

    def _emit_row(self, row: int) -> None:
        m_idx = self.model.index(row, 0)
        self.model.dataChanged.emit(m_idx, m_idx)

    # ---- ajuste de sincronía y apariencia ----
    def adjust_offset(self, delta_ms: int) -> None:
        self._live_offset_ms += delta_ms
        self.lbl_offset.setText(f"{self._live_offset_ms:+d} ms" if self._live_offset_ms else "0 ms")
        self.btn_save_offset.setEnabled(bool(self._lrc_path and self._live_offset_ms != 0))

    def _save_offset_to_file(self) -> None:
        if not self._lrc_path:
            return
        try:
            new_total = self._doc.offset_ms + self._live_offset_ms
            save_lrc_offset(self._lrc_path, new_total)
            with open(self._lrc_path, "rb") as f:
                self._doc = parse_lrc_bytes(f.read())
            self._live_offset_ms = 0
            self.lbl_offset.setText("0 ms")
            self._apply_result(LyricsResult(doc=self._doc, source="sidecar", lrc_path=self._lrc_path))
            self.lbl_note.setText(t("offset_saved"))
            self.lbl_note.setVisible(True)
        except OSError:
            pass

    def _change_font(self, delta: int) -> None:
        self._delegate.font_size = max(12, min(34, self._delegate.font_size + delta))
        self._save_pref("lyrics_font_size", self._delegate.font_size)
        self.list.doItemsLayout()

    def _toggle_align(self) -> None:
        if self._delegate.align == Qt.AlignmentFlag.AlignLeft:
            self._delegate.align = Qt.AlignmentFlag.AlignHCenter
            self._save_pref("lyrics_align", "center")
        else:
            self._delegate.align = Qt.AlignmentFlag.AlignLeft
            self._save_pref("lyrics_align", "left")
        self.retranslate()
        self.list.viewport().update()

    def _cycle_dim(self) -> None:
        levels = (150, 110, 70)
        cur = self._delegate.dim_alpha
        nxt = levels[(levels.index(cur) + 1) % len(levels)] if cur in levels else levels[0]
        self._delegate.dim_alpha = nxt
        self._save_pref("lyrics_dim", nxt)
        self.list.viewport().update()

    def _pick_lyrics_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, t("pick_lyrics_folder"))
        if folder:
            self._save_pref("lyrics_folder", folder)
            if self._track_path:
                res = discover_local_lyrics(self._track_path, self._track_artist, self._track_title, folder)
                if res is not None:
                    self._apply_result(res)

    def search_online_current(self) -> None:
        if not self.chk_online.isChecked():
            self.lbl_note.setText(t("online_disabled"))
            self.lbl_note.setVisible(True)
            return
        if not self._track_title:
            return

        sidecar_lrc = (
            os.path.splitext(self._track_path)[0] + ".lrc"
            if self._track_path and os.path.isfile(self._track_path)
            else ""
        )
        has_existing_lrc = bool(
            (self._lrc_path and os.path.isfile(self._lrc_path))
            or (sidecar_lrc and os.path.isfile(sidecar_lrc))
            or self._doc.is_synced
        )
        if has_existing_lrc:
            ans = QMessageBox.question(
                self,
                "Archivo LRC existente",
                "Ya hay un archivo LRC, ¿desea reemplazarlo?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                return

        self.lbl_note.setText(t("searching_online"))
        self.lbl_note.setVisible(True)
        path, art, tit, dur = self._track_path, self._track_artist, self._track_title, self._track_duration_s

        def worker():
            res = fetch_lrclib_lyrics(art, tit, dur)
            self._online_result.emit(path, res)

        threading.Thread(target=worker, daemon=True).start()

    def _on_online_result(self, path: str, res) -> None:
        if path != self._track_path:
            return
        if res is not None:
            self._apply_result(res)
        else:
            self.lbl_note.setVisible(False)

    # ---- seek y carga manual / drag & drop ----
    def _on_item_clicked(self, index) -> None:
        ms = index.data(_TIME_ROLE)
        if isinstance(ms, int):
            self.seek_requested.emit(max(0, ms - self._live_offset_ms))

    def _pick_lrc(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, t("pick_lrc"), "", "Lyrics (*.lrc *.txt)")
        if path:
            self.load_lrc_file(path)

    def load_lrc_file(self, path: str) -> None:
        try:
            with open(path, "rb") as f:
                doc = parse_lrc_bytes(f.read())
            self._live_offset_ms = 0
            self.lbl_offset.setText("0 ms")
            self._apply_result(
                LyricsResult(doc=doc, source="manual", lrc_path=path if path.lower().endswith(".lrc") else None)
            )
        except OSError:
            pass

    def dragEnterEvent(self, e) -> None:
        if e.mimeData().hasUrls():
            for u in e.mimeData().urls():
                if u.toLocalFile().lower().endswith((".lrc", ".txt")):
                    e.acceptProposedAction()
                    return

    def dropEvent(self, e) -> None:
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if p.lower().endswith((".lrc", ".txt")):
                self.load_lrc_file(p)
                break

    def paintEvent(self, event) -> None:
        if self._transparent_bg:
            return
        p = QPainter(self)
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0.0, self._bg_color.lighter(112))
        grad.setColorAt(1.0, self._bg_color.darker(135))
        p.fillRect(self.rect(), grad)
