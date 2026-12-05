import os

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QPoint,
    QRect,
    QRectF,
    QTimer,
    Qt,
    QVariantAnimation,
)
from PySide6.QtGui import (
    QBitmap,
    QColor,
    QFont,
    QFontMetrics,
    QKeySequence,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRegion,
    QShortcut,
)
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QLabel,
    QLineEdit,
    QListView,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from Conf_idioma.idioma_manager import tr
from Downloader import obtener_ultimo_formato
from ui.progress_bar import draw_progress_bar
from ui.styles import THEME_DARK, resource_path
from ui.temas import TemasPage
from ui.theme_manager import theme_manager
from ui.interfaz_principal import SongDelegate, SongListModel
from ui.reportes import ReportesPage


CANVAS_WIDTH = 1317
CANVAS_HEIGHT = 822
RECORD_CENTER = QPoint(460, 410)
ROTATION_PER_SONG = 24
ROTATION_DURATION_PER_SONG_MS = 1300
MAX_ROTATION_SPEED_FACTOR = 4
ROTATION_IDLE_TIMEOUT_MS = 250
TRACK_ROW_Y = (300, 354, 408, 462, 516)
TRACK_ROW_INDENTS = (28, 14, 0, 14, 28)
TRACK_CENTER_ROW = 2


def _visible_track_indices(current_index, song_count):
    return tuple(
        index if 0 <= index < song_count else None
        for index in range(
            current_index - TRACK_CENTER_ROW,
            current_index + TRACK_CENTER_ROW + 1,
        )
    )


class VinylSurface(QWidget):
    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        theme = theme_manager.current_theme
        self.background = self._load_image(theme.background_path)
        self.record = self._load_image(theme.record_path)
        self.album_placeholder = self._load_image(theme.album_placeholder_path)
        self.songs = []
        self.items = []
        self.current_index = 0
        self.rotation = 0.0
        self._rotation_target = 0.0
        self._rotation_direction = 0
        self._rotation_burst_steps = 0
        self._record_drag_y = None
        self._drag_distance = 0
        self._window_drag_offset = None
        self._selection_click_index = None
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")

        self._rotation_animation = QVariantAnimation(self)
        self._rotation_animation.setDuration(ROTATION_DURATION_PER_SONG_MS)
        self._rotation_animation.setEasingCurve(QEasingCurve.Type.Linear)
        self._rotation_animation.valueChanged.connect(self._set_rotation)

        self._rotation_settle_timer = QTimer(self)
        self._rotation_settle_timer.setSingleShot(True)
        self._rotation_settle_timer.setInterval(ROTATION_IDLE_TIMEOUT_MS)
        self._rotation_settle_timer.timeout.connect(self._settle_rotation_burst)

    @staticmethod
    def _load_image(relative_path):
        if not relative_path:
            raise ValueError("El tema Vinyl no tiene definida una imagen requerida.")
        image_path = resource_path(relative_path)
        if not os.path.isfile(image_path):
            raise FileNotFoundError(
                f"No se encontró el recurso del tema: {image_path}"
            )
        pixmap = QPixmap(image_path)
        if pixmap.isNull():
            raise OSError(f"No se pudo cargar el recurso del tema: {image_path}")
        return pixmap

    def resizeEvent(self, _event):
        super().resizeEvent(_event)
        shape_image = self.background.toImage().scaled(
            self.size(),
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        shape_painter = QPainter(shape_image)
        shape_painter.drawPixmap(
            QRect(0, 0, self.width(), self.height()),
            self.record,
        )
        shape_painter.end()
        alpha_mask = shape_image.createAlphaMask()
        self.window.setMask(QRegion(QBitmap.fromImage(alpha_mask)))
        vinyl_ui = getattr(self.window, "vinyl_ui", None)
        if vinyl_ui is not None:
            vinyl_ui._position_controls()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.scale(
            self.width() / CANVAS_WIDTH,
            self.height() / CANVAS_HEIGHT,
        )
        canvas_rect = QRectF(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT)
        painter.drawPixmap(canvas_rect, self.background, QRectF(self.background.rect()))

        painter.save()
        painter.translate(RECORD_CENTER.x(), RECORD_CENTER.y())
        painter.rotate(self.rotation)
        painter.translate(-RECORD_CENTER.x(), -RECORD_CENTER.y())
        painter.drawPixmap(canvas_rect, self.record, QRectF(self.record.rect()))
        painter.restore()

        self._draw_album(painter)
        self._draw_track_names(painter)
        painter.end()

    def _draw_album(self, painter):
        song = self.songs[self.current_index] if self.songs else None
        item = self.items[self.current_index] if self.items else None
        cover = item.get("cover_pixmap") if item else None
        if not isinstance(cover, QPixmap) or cover.isNull():
            painter.drawPixmap(
                QRectF(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT),
                self.album_placeholder,
                QRectF(self.album_placeholder.rect()),
            )
        else:
            cover_rect = QRectF(
                RECORD_CENTER.x() - 124,
                RECORD_CENTER.y() - 124,
                248,
                248,
            )
            cover_path = QPainterPath()
            cover_path.addEllipse(cover_rect)
            painter.save()
            painter.setClipPath(cover_path)
            painter.drawPixmap(cover_rect, cover, QRectF(cover.rect()))
            painter.restore()
            painter.setPen(QPen(QColor("#D4D4D4"), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(cover_rect)

        if not song:
            return

        info_rect = QRectF(350, 452, 220, 76)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(18, 19, 19, 205))
        painter.drawRoundedRect(info_rect, 8, 8)

        title_font = QFont("Segoe UI", 9, QFont.Weight.Bold)
        painter.setFont(title_font)
        painter.setPen(QColor("#FFFFFF"))
        title = QFontMetrics(title_font).elidedText(
            song.get("name", ""),
            Qt.TextElideMode.ElideRight,
            int(info_rect.width() - 18),
        )
        painter.drawText(
            QRect(
                int(info_rect.left() + 8),
                int(info_rect.top() + 5),
                int(info_rect.width() - 16),
                22,
            ),
            int(Qt.AlignmentFlag.AlignCenter),
            title,
        )

        artist_font = QFont("Segoe UI", 8)
        painter.setFont(artist_font)
        painter.setPen(QColor("#D8D8D8"))
        artist = QFontMetrics(artist_font).elidedText(
            song.get("artist", ""),
            Qt.TextElideMode.ElideRight,
            int(info_rect.width() - 18),
        )
        painter.drawText(
            QRect(
                int(info_rect.left() + 8),
                int(info_rect.top() + 27),
                int(info_rect.width() - 16),
                18,
            ),
            int(Qt.AlignmentFlag.AlignCenter),
            artist,
        )

        status_rect = QRectF(
            info_rect.left() + 12,
            info_rect.bottom() - 22,
            info_rect.width() - 24,
            16,
        )
        draw_progress_bar(
            painter,
            status_rect,
            item.get("state", "pending") if item else "pending",
            item.get("started_at") if item else None,
        )

    def _draw_track_names(self, painter):
        if not self.songs:
            return
        for row, song_index in enumerate(
            _visible_track_indices(self.current_index, len(self.songs))
        ):
            if song_index is None:
                continue
            offset = song_index - self.current_index
            is_current = offset == 0
            if is_current:
                opacity = 1.0
            elif offset > 0:
                opacity = max(0.24, 0.72 - 0.16 * (offset - 1))
            else:
                opacity = max(0.18, 0.55 + 0.12 * offset)
            song = self.songs[song_index]
            y = TRACK_ROW_Y[row]
            font = QFont(
                "Segoe UI",
                15 if is_current else 12,
                QFont.Weight.Bold if is_current else QFont.Weight.Normal,
            )
            painter.setFont(font)
            painter.setOpacity(opacity)
            painter.setPen(QColor("#FFFFFF"))
            indent = TRACK_ROW_INDENTS[row]
            title = QFontMetrics(font).elidedText(
                song.get("name", ""),
                Qt.TextElideMode.ElideRight,
                232,
            )
            selected = self.items[song_index].get("selected", True)
            check_x = 72 + indent
            check_rect = QRectF(check_x, y + 10, 16, 16)
            painter.setPen(QPen(QColor(THEME_DARK["accent"]), 1.5))
            painter.setBrush(
                QColor(THEME_DARK["accent"])
                if selected
                else QColor(20, 20, 20, 90)
            )
            painter.drawRoundedRect(check_rect, 3, 3)
            if selected:
                painter.setPen(QPen(QColor("#24231D"), 1.5))
                painter.drawLine(check_x + 3, y + 18, check_x + 7, y + 22)
                painter.drawLine(check_x + 7, y + 22, check_x + 14, y + 13)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(
                QRect(96 + indent, y, 240, 38),
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                title,
            )
        painter.setOpacity(1.0)

    def set_songs(self, songs, items, current_index=None, animate=False):
        self.songs = songs
        self.items = items
        if current_index is not None:
            self.current_index = current_index
        self.current_index = min(self.current_index, max(0, len(songs) - 1))
        self._request_current_cover()
        if animate and songs:
            self.spin()
        self._update_navigation_buttons()
        self.update()

    def set_current_index(self, index, animate=False):
        if not self.songs:
            self.current_index = 0
            self.update()
            return
        index = max(0, min(index, len(self.songs) - 1))
        if index == self.current_index:
            return
        song_delta = index - self.current_index
        self.current_index = index
        self._request_current_cover()
        if animate:
            self.spin(song_delta)
        self._update_navigation_buttons()
        self.update()

    def _update_navigation_buttons(self):
        vinyl_ui = getattr(self.window, "vinyl_ui", None)
        if vinyl_ui is not None:
            vinyl_ui.update_navigation_buttons(
                self.current_index,
                len(self.songs),
            )

    def _request_current_cover(self):
        if not self.songs or not self.items:
            return
        item = self.items[self.current_index]
        cover_url = self.songs[self.current_index].get("cover_url")
        if not item.get("cover_requested"):
            item["cover_requested"] = True
            self.window._request_cover(self.current_index, cover_url)

    def spin(self, song_delta=1):
        if not song_delta:
            return
        direction = 1 if song_delta > 0 else -1
        direction_changed = (
            self._rotation_direction
            and direction != self._rotation_direction
        )
        animation_running = (
            self._rotation_animation.state()
            == QAbstractAnimation.State.Running
        )
        if direction_changed:
            self._rotation_target = (
                self.rotation + direction * ROTATION_PER_SONG
            )
            self._rotation_burst_steps = 1
        elif animation_running:
            self._rotation_target += song_delta * ROTATION_PER_SONG
            self._rotation_burst_steps += abs(song_delta)
        else:
            self._rotation_target = (
                self.rotation + song_delta * ROTATION_PER_SONG
            )
            self._rotation_burst_steps = abs(song_delta)
        self._rotation_direction = direction
        self._rotation_settle_timer.start()
        self._animate_rotation_to_target()

    def _settle_rotation_burst(self):
        burst_steps = self._rotation_burst_steps
        self._rotation_burst_steps = 0
        if burst_steps <= 1 or not self._rotation_direction:
            return
        self._rotation_target = (
            self.rotation + self._rotation_direction * ROTATION_PER_SONG
        )
        self._animate_rotation_to_target()

    def _animate_rotation_to_target(self):
        turns = abs(self._rotation_target - self.rotation) / ROTATION_PER_SONG
        if not turns:
            self._rotation_animation.stop()
            self._rotation_target = self.rotation
            return
        speed_factor = min(turns, MAX_ROTATION_SPEED_FACTOR)
        duration = round(
            ROTATION_DURATION_PER_SONG_MS * turns / speed_factor
        )
        self._rotation_animation.stop()
        self._rotation_animation.setDuration(max(1, duration))
        self._rotation_animation.setStartValue(self.rotation)
        self._rotation_animation.setEndValue(self._rotation_target)
        self._rotation_animation.start()

    def _set_rotation(self, value):
        self.rotation = float(value)
        self.update()

    def refresh(self):
        self.update()

    def _change_song(self, direction):
        self.set_current_index(self.current_index + direction, animate=True)

    def move_selection(self, direction):
        self._change_song(direction)

    def _is_over_record(self, point):
        source_x = point.x() * CANVAS_WIDTH / max(1, self.width())
        source_y = point.y() * CANVAS_HEIGHT / max(1, self.height())
        dx = source_x - RECORD_CENTER.x()
        dy = source_y - RECORD_CENTER.y()
        return dx * dx + dy * dy <= 395 * 395

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        if self._is_over_record(event.position()):
            source_x = event.position().x() * CANVAS_WIDTH / max(1, self.width())
            source_y = (
                event.position().y()
                * CANVAS_HEIGHT
                / max(1, self.height())
            )
            self._selection_click_index = None
            for top, indent, index in zip(
                TRACK_ROW_Y,
                TRACK_ROW_INDENTS,
                _visible_track_indices(
                    self.current_index,
                    len(self.songs),
                ),
            ):
                if (
                    index is not None
                    and top <= source_y <= top + 38
                    and 65 + indent <= source_x <= 345 + indent
                ):
                    self._selection_click_index = index
                    break
            self._record_drag_y = event.globalPosition().toPoint().y()
            self._drag_distance = 0
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        else:
            self._window_drag_offset = (
                event.globalPosition().toPoint()
                - self.window.frameGeometry().topLeft()
            )
        event.accept()

    def mouseMoveEvent(self, event):
        if self._record_drag_y is not None:
            current_y = event.globalPosition().toPoint().y()
            self._drag_distance += current_y - self._record_drag_y
            self._record_drag_y = current_y
            while self._drag_distance >= 65:
                self._change_song(1)
                self._drag_distance -= 65
            while self._drag_distance <= -65:
                self._change_song(-1)
                self._drag_distance += 65
            event.accept()
            return
        if self._window_drag_offset is not None:
            self.window.move(
                event.globalPosition().toPoint() - self._window_drag_offset
            )
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if (
                self._selection_click_index is not None
                and abs(self._drag_distance) < 8
                and self._selection_click_index < len(self.items)
            ):
                index = self._selection_click_index
                current = self.items[index].get("selected", True)
                self.window.model.setData(
                    self.window.model.index(index, 0),
                    (
                        Qt.CheckState.Unchecked
                        if current
                        else Qt.CheckState.Checked
                    ),
                    Qt.ItemDataRole.CheckStateRole,
                )
            self._selection_click_index = None
            self._record_drag_y = None
            self._window_drag_offset = None
            self.unsetCursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        if not self._is_over_record(event.position()) or not self.songs:
            event.ignore()
            return
        delta = event.angleDelta().y()
        if delta:
            self._change_song(-1 if delta > 0 else 1)
        event.accept()


class VinylPlayerUi:
    def __init__(self, window):
        self.window = window
        self.surface = None
        self._theme_dialog = None

    def setup_ui(self):
        window = self.window
        window.vinyl_ui = self
        self.surface = VinylSurface(window)
        window.setCentralWidget(self.surface)

        window.url_entry = QLineEdit(self.surface)
        window.url_entry.setPlaceholderText(tr("home_placeholder"))
        window.url_entry.returnPressed.connect(window.iniciar_busqueda)

        window.btn_buscar = QPushButton(tr("btn_buscar"), self.surface)
        window.btn_buscar.setObjectName("primaryButton")
        window.btn_buscar.clicked.connect(window.iniciar_busqueda)

        window.btn_limpiar = QPushButton(tr("btn_limpiar"), self.surface)
        window.btn_limpiar.clicked.connect(window.limpiar_busqueda)

        window.btn_descargar = QPushButton(
            tr("home_descargar_sel"),
            self.surface,
        )
        window.btn_descargar.clicked.connect(window.iniciar_descarga)

        window.btn_pausar = QPushButton(tr("btn_pausar"), self.surface)
        window.btn_pausar.setEnabled(False)
        window.btn_pausar.clicked.connect(window.toggle_pausa)

        window.btn_detener = QPushButton(tr("btn_detener"), self.surface)
        window.btn_detener.setEnabled(False)
        window.btn_detener.clicked.connect(window.detener_descarga)

        window.lbl_formato = QLabel(tr("home_formato_label"), self.surface)
        window.lbl_formato.setStyleSheet(
            f"color: {THEME_DARK['foreground']}; background: transparent;"
        )
        window.combo_formato = QComboBox(self.surface)
        window.combo_formato.addItems(["mp3", "m4a"])
        formato = obtener_ultimo_formato()
        if formato in ("mp3", "m4a"):
            window.combo_formato.setCurrentText(formato)
        window.combo_formato.currentTextChanged.connect(window.cambiar_formato)

        self.theme_button = QPushButton(tr("temas_cambiar_tema"), self.surface)
        self.theme_button.clicked.connect(self._show_themes)
        self.previous_button = QPushButton(tr("vinyl_anterior"), self.surface)
        self.previous_button.clicked.connect(
            lambda: self.surface.move_selection(-1)
        )
        self.next_button = QPushButton(tr("vinyl_siguiente"), self.surface)
        self.next_button.clicked.connect(
            lambda: self.surface.move_selection(1)
        )
        self._up_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Up), window)
        self._up_shortcut.activated.connect(
            lambda: self.surface.move_selection(-1)
        )
        self._down_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Down), window)
        self._down_shortcut.activated.connect(
            lambda: self.surface.move_selection(1)
        )

        window.lbl_estado_izq = QLabel(tr("home_estado_listo"), self.surface)
        window.lbl_estado_der = QLabel("", self.surface)
        for label in (window.lbl_estado_izq, window.lbl_estado_der):
            label.setStyleSheet(
                f"color: {THEME_DARK['foreground']}; background: transparent;"
            )

        self.minimize_button = QToolButton(self.surface)
        self.minimize_button.setObjectName("windowControlButton")
        self.minimize_button.setText("-")
        self.minimize_button.setToolTip(tr("vinyl_minimizar"))
        self.minimize_button.setAccessibleName(tr("vinyl_minimizar"))
        self.minimize_button.clicked.connect(window.showMinimized)
        self.close_button = QToolButton(self.surface)
        self.close_button.setObjectName("windowControlButton")
        self.close_button.setText("X")
        self.close_button.setToolTip(tr("vinyl_cerrar"))
        self.close_button.setAccessibleName(tr("vinyl_cerrar"))
        self.close_button.clicked.connect(window.salir_programa)
        for button in (self.minimize_button, self.close_button):
            button.setStyleSheet(
                f"QToolButton#windowControlButton {{"
                f"color: {THEME_DARK['foreground']};"
                f"background-color: {THEME_DARK['button']};"
                f"border: 1px solid {THEME_DARK['outline']};"
                "border-radius: 6px; font-size: 15pt; font-weight: 700;"
                "padding: 0px;}"
                f"QToolButton#windowControlButton:hover {{"
                f"background-color: {THEME_DARK['button_active']};"
                "}"
            )

        window.list_view = QListView(window)
        window.model = SongListModel(window)
        window.list_view.setModel(window.model)
        window.delegate = SongDelegate(window._request_cover, window.list_view)
        window.list_view.setItemDelegate(window.delegate)
        window.list_view.hide()
        window.scrollbar = window.list_view.verticalScrollBar()
        window.lbl_lista_count = QLabel(window)
        window.lbl_lista_count.hide()
        window.reportes_page = ReportesPage()

        self._position_controls()
        self.update_navigation_buttons(
            self.surface.current_index,
            len(self.surface.songs),
        )
        window._actualizar_reportes()

    def _position_controls(self):
        surface = self.surface
        if (
            surface is None
            or not hasattr(self.window, "url_entry")
            or not hasattr(self, "theme_button")
        ):
            return
        sx = surface.width() / CANVAS_WIDTH
        sy = surface.height() / CANVAS_HEIGHT

        def place(widget, x, y, width, height):
            widget.setGeometry(
                round(x * sx),
                round(y * sy),
                round(width * sx),
                round(height * sy),
            )

        window = self.window
        place(window.url_entry, 870, 108, 250, 46)
        place(window.btn_buscar, 870, 167, 118, 44)
        place(window.btn_limpiar, 995, 167, 125, 44)
        place(window.btn_descargar, 870, 225, 250, 44)
        place(window.btn_pausar, 870, 282, 118, 42)
        place(window.btn_detener, 995, 282, 125, 42)
        place(window.lbl_formato, 870, 341, 72, 40)
        place(window.combo_formato, 942, 340, 178, 42)
        place(self.theme_button, 870, 397, 250, 44)
        place(self.previous_button, 870, 455, 122, 42)
        place(self.next_button, 998, 455, 122, 42)
        place(window.lbl_estado_izq, 870, 690, 250, 26)
        place(window.lbl_estado_der, 870, 718, 250, 26)
        place(self.minimize_button, 1048, 40, 36, 34)
        place(self.close_button, 1090, 40, 36, 34)

    def set_songs(self, songs, items, current_index=None, animate=False):
        self.surface.set_songs(
            songs,
            items,
            current_index=current_index,
            animate=animate,
        )

    def set_current_index(self, index, animate=False):
        self.surface.set_current_index(index, animate=animate)

    def refresh(self):
        self.surface.refresh()

    def update_navigation_buttons(self, current_index, song_count):
        self.previous_button.setEnabled(song_count > 0 and current_index > 0)
        self.next_button.setEnabled(
            song_count > 0 and current_index < song_count - 1
        )

    def _show_themes(self):
        dialog = QDialog(self.window)
        dialog.setWindowTitle(tr("temas_titulo"))
        dialog.resize(720, 660)
        layout = QVBoxLayout(dialog)
        scroll_area = QScrollArea(dialog)
        scroll_area.setWidgetResizable(True)
        themes_page = TemasPage()
        themes_page.aplicar_tema_solicitado.connect(
            self.window.seleccionar_tema
        )
        scroll_area.setWidget(themes_page)
        layout.addWidget(scroll_area)
        self._theme_dialog = dialog
        dialog.exec()