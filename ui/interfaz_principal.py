# interfaz_principal.py

import os

from PySide6.QtCore import (
    QAbstractListModel,
    QEvent,
    QModelIndex,
    QRect,
    QRectF,
    QSettings,
    QSize,
    Qt,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QPushButton,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from Conf_idioma.idioma_manager import obtener_idioma, tr
from Downloader import obtener_ultimo_formato
from meisplayer.ui.download_history_view import DownloadHistoryView
from meisplayer.ui.theme.palette import live_theme_bus
from meisplayer.ui.web_search_view import WebSearchView
from ui.apoyar import ApoyarPage
from ui.configuracion import ConfiguracionPage
from ui.progress_bar import draw_progress_bar
from ui.reportes import ReportesPage
from ui.styles import (
    THEME_DARK,
    cargar_fuente_custom,
    obtener_familia_fuente_actual,
    resource_path,
)
from ui.temas import TemasPage
from ui.theme_manager import theme_manager


ROW_HEIGHT = 64
NAV_BUTTON_SIZE = (174, 40)

_NAV_DESCARGA_LABELS = {
    "esp": "Descarga",
    "eng": "Download",
    "prt": "Download",
    "itl": "Download",
}


def _texto_nav_descarga() -> str:
    return _NAV_DESCARGA_LABELS.get(obtener_idioma(), "Descarga")


class SongListModel(QAbstractListModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.songs = []
        self.items = []

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.songs)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self.items):
            return None
        if role == Qt.ItemDataRole.CheckStateRole:
            return (
                Qt.CheckState.Checked
                if self.items[index.row()]["selected"]
                else Qt.CheckState.Unchecked
            )
        if role == Qt.ItemDataRole.UserRole:
            return self.songs[index.row()]
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole):
        if (
            role != Qt.ItemDataRole.CheckStateRole
            or not index.isValid()
            or index.row() >= len(self.items)
        ):
            return False
        self.items[index.row()]["selected"] = value == Qt.CheckState.Checked
        self.dataChanged.emit(
            index,
            index,
            [Qt.ItemDataRole.CheckStateRole],
        )
        return True

    def set_records(self, songs, items):
        self.beginResetModel()
        self.songs = songs
        self.items = items
        self.endResetModel()

    def refresh_row(self, row):
        if 0 <= row < len(self.items):
            index = self.index(row, 0)
            self.dataChanged.emit(
                index,
                index,
                [Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.CheckStateRole],
            )

    def refresh_all(self):
        if self.items:
            self.dataChanged.emit(
                self.index(0, 0),
                self.index(len(self.items) - 1, 0),
                [Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.CheckStateRole],
            )


class SongDelegate(QStyledItemDelegate):
    def __init__(self, request_cover, parent=None):
        super().__init__(parent)
        self.request_cover = request_cover

    def sizeHint(self, option, index):
        width = option.rect.width() if index.isValid() else 0
        return QSize(width, ROW_HEIGHT)

    def paint(self, painter, option, index):
        model = index.model()
        song = model.data(index, Qt.ItemDataRole.UserRole)
        if not song:
            return
        item = model.items[index.row()]
        row_rect = QRectF(option.rect.adjusted(3, 2, -3, -2))
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(
            QColor(THEME_DARK["outline"] if hovered else THEME_DARK["background"])
        )
        painter.setBrush(
            QColor(THEME_DARK["hover"] if hovered else THEME_DARK["background"])
        )
        painter.drawRoundedRect(row_rect, 6, 6)

        check_rect = QRectF(row_rect.left() + 10, row_rect.center().y() - 8, 16, 16)
        is_checked = item["selected"]
        painter.setPen(
            QColor(THEME_DARK["accent"] if is_checked else THEME_DARK["outline"])
        )
        painter.setBrush(
            QColor(THEME_DARK["accent"] if is_checked else THEME_DARK["field"])
        )
        painter.drawRoundedRect(check_rect, 3, 3)
        if is_checked:
            painter.setPen(QPen(QColor(THEME_DARK["check_mark"]), 2))
            painter.drawLine(
                check_rect.left() + 3,
                check_rect.center().y(),
                check_rect.left() + 7,
                check_rect.bottom() - 3,
            )
            painter.drawLine(
                check_rect.left() + 7,
                check_rect.bottom() - 3,
                check_rect.right() - 3,
                check_rect.top() + 3,
            )

        cover_rect = QRectF(row_rect.left() + 36, row_rect.top() + 6, 48, 48)
        pixmap = item.get("cover_pixmap")
        if pixmap is None and not item.get("cover_requested"):
            item["cover_requested"] = True
            self.request_cover(index.row(), song.get("cover_url"))
        if isinstance(pixmap, QPixmap) and not pixmap.isNull():
            path = QPainterPath()
            path.addRoundedRect(cover_rect, 4, 4)
            painter.setClipPath(path)
            painter.drawPixmap(cover_rect.toRect(), pixmap)
            painter.setClipping(False)
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(THEME_DARK["field"]))
            painter.drawRoundedRect(cover_rect, 4, 4)

        progress_width = min(170, max(125, int(row_rect.width() * 0.22)))
        progress_rect = QRectF(
            row_rect.right() - progress_width - 10,
            row_rect.center().y() - 11,
            progress_width,
            22,
        )
        text_left = cover_rect.right() + 10
        duration_width = 58
        duration_right = progress_rect.left() - 10
        duration_left = duration_right - duration_width
        text_width = max(30, int(duration_left - 10 - text_left))

        title_font = QFont(
            obtener_familia_fuente_actual(),
            10,
            QFont.Weight.Bold,
        )
        painter.setFont(title_font)
        painter.setPen(QColor(THEME_DARK["foreground"]))
        title = QFontMetrics(title_font).elidedText(
            song.get("name", ""),
            Qt.TextElideMode.ElideRight,
            text_width,
        )
        painter.drawText(
            QRect(
                int(text_left),
                int(row_rect.top() + 8),
                text_width,
                20,
            ),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            title,
        )

        metadata_font = QFont(obtener_familia_fuente_actual(), 8)
        painter.setFont(metadata_font)
        painter.setPen(QColor(THEME_DARK["secondary"]))
        artist = QFontMetrics(metadata_font).elidedText(
            song.get("artist", ""),
            Qt.TextElideMode.ElideRight,
            text_width,
        )
        painter.drawText(
            QRect(
                int(text_left),
                int(row_rect.top() + 31),
                text_width,
                18,
            ),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            artist,
        )
        painter.drawText(
            QRect(
                int(duration_left),
                int(row_rect.top() + 31),
                duration_width,
                18,
            ),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight),
            song.get("duration_str", ""),
        )
        draw_progress_bar(
            painter,
            progress_rect,
            item["state"],
            item.get("started_at"),
        )
        painter.restore()

    def editorEvent(self, event, model, option, index):
        if event.type() == QEvent.Type.MouseButtonRelease:
            if event.button() != Qt.MouseButton.LeftButton:
                return False
            check_rect = QRect(
                option.rect.left() + 13,
                option.rect.center().y() - 8,
                16,
                16,
            )
            if check_rect.contains(event.position().toPoint()):
                current = model.data(index, Qt.ItemDataRole.CheckStateRole)
                new_value = (
                    Qt.CheckState.Unchecked
                    if current == Qt.CheckState.Checked
                    else Qt.CheckState.Checked
                )
                return model.setData(index, new_value, Qt.ItemDataRole.CheckStateRole)
        return False


class UiVentanaPrincipal:
    def __init__(self, window):
        self.window = window

    def setup_ui(self):
        window = self.window
        if theme_manager.current_theme.layout == "vinyl":
            from ui.vinyl_player import VinylPlayerUi

            window.vinyl_ui = VinylPlayerUi(window)
            window.vinyl_ui.setup_ui()
            return

        central = QWidget()
        window.setCentralWidget(central)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(198)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(12, 20, 12, 16)
        sidebar_layout.setSpacing(4)

        brand_label = QLabel("Mei's Player", sidebar)
        brand_label.setObjectName("sidebarBrand")
        brand_label.setFont(QFont("Segoe UI", 14, QFont.Weight.ExtraBold))
        brand_label.setStyleSheet(
            f"color: {THEME_DARK['foreground']}; background: transparent; padding: 2px 10px 14px 10px;"
        )
        sidebar_layout.addWidget(brand_label)
        window._sidebar_brand_label = brand_label

        window.page_stack = QStackedWidget()
        window.nav_group = QButtonGroup(window)
        window.nav_group.setExclusive(True)
        window.nav_buttons = []
        window._nav_icon_names = []

        # Tras insertar 'Reproductor' (0) y 'Explorar' (2) por integration.py:
        # 1. Reproductor | 2. Descarga | 3. Explorar | 4. Reportes | 5. Temas | 6. Configuración | 7. Apoyar
        navigation = [
            (_texto_nav_descarga(), 0, "download"),
            (tr("nav_reportes"), 1, "report"),
            (tr("nav_temas"), 2, "palette"),
            (tr("nav_configuracion"), 3, "settings"),
            (tr("nav_apoyar"), 4, "kofi"),
        ]
        for label, page_index, icon_name in navigation:
            button = QToolButton()
            button.setText(f"  {label}")
            button.setIcon(make_icon(icon_name))
            button.setIconSize(QSize(18, 18))
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            button.setObjectName("navButton")
            button.setFixedSize(*NAV_BUTTON_SIZE)
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(
                lambda checked=False, index=page_index: window._select_page(index)
            )
            window.nav_group.addButton(button, page_index)
            sidebar_layout.addWidget(
                button,
                alignment=Qt.AlignmentFlag.AlignHCenter,
            )
            window.nav_buttons.append(button)
            window._nav_icon_names.append((button, icon_name))
        sidebar_layout.addStretch(1)

        exit_button = QToolButton()
        exit_button.setText(f"  {tr('nav_cerrar')}")
        exit_button.setToolTip(tr("nav_cerrar_tooltip"))
        exit_button.setIcon(make_icon("exit"))
        exit_button.setIconSize(QSize(18, 18))
        exit_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        exit_button.setObjectName("navButton")
        exit_button.setFixedSize(*NAV_BUTTON_SIZE)
        exit_button.setCursor(Qt.CursorShape.PointingHandCursor)
        exit_button.clicked.connect(window.salir_programa)
        sidebar_layout.addWidget(
            exit_button,
            alignment=Qt.AlignmentFlag.AlignHCenter,
        )
        window._exit_button = exit_button
        root_layout.addWidget(sidebar)

        # ---- Pestaña "Descarga" con 3 opciones: Por URL | Búsqueda web | Historial ----
        download_page = QWidget()
        window.download_page = download_page
        dl_root = QVBoxLayout(download_page)
        dl_root.setContentsMargins(24, 18, 24, 18)
        dl_root.setSpacing(12)

        switcher_row = QHBoxLayout()
        switcher_row.setSpacing(8)
        window.download_mode_group = QButtonGroup(window)
        window.download_mode_group.setExclusive(True)
        window.btn_dl_mode_url = QPushButton("Por URL")
        window.btn_dl_mode_web = QPushButton("Búsqueda web")
        window.btn_dl_mode_history = QPushButton("Historial")
        for idx, btn in enumerate(
            (window.btn_dl_mode_url, window.btn_dl_mode_web, window.btn_dl_mode_history)
        ):
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            window.download_mode_group.addButton(btn, idx)
            switcher_row.addWidget(btn)
        switcher_row.addStretch(1)
        dl_root.addLayout(switcher_row)

        window.download_stack = QStackedWidget()

        # [0] Sub-vista: Por URL
        url_page = QWidget()
        layout = QVBoxLayout(url_page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        heading_layout = QVBoxLayout()
        heading_layout.setSpacing(0)
        logo_layout = QHBoxLayout()
        logo_layout.setSpacing(12)
        window._ornament_before = QLabel()
        logo_layout.addWidget(
            window._ornament_before,
            alignment=Qt.AlignmentFlag.AlignVCenter,
        )
        logo = QLabel("Mei's Player")
        logo_font = cargar_fuente_custom()
        logo.setFont(logo_font)
        window._logo_label = logo
        window._logo_font = logo_font
        logo_layout.addWidget(logo)
        window._ornament_after = QLabel()
        logo_layout.addWidget(
            window._ornament_after,
            alignment=Qt.AlignmentFlag.AlignVCenter,
        )
        logo_layout.addStretch()
        heading_layout.addLayout(logo_layout)
        window._subtitle_label = QLabel(tr("home_subtitulo"))
        heading_layout.addWidget(window._subtitle_label)
        layout.addLayout(heading_layout)

        search_layout = QHBoxLayout()
        window.url_entry = QLineEdit()
        window.url_entry.setPlaceholderText(tr("home_placeholder"))
        window.url_entry.returnPressed.connect(window.iniciar_busqueda)
        search_layout.addWidget(window.url_entry, 1)
        window.btn_buscar = QPushButton(tr("btn_buscar"))
        window.btn_buscar.setObjectName("primaryButton")
        window.btn_buscar.clicked.connect(window.iniciar_busqueda)
        search_layout.addWidget(window.btn_buscar)
        window.btn_limpiar = QPushButton(tr("btn_limpiar"))
        window.btn_limpiar.clicked.connect(window.limpiar_busqueda)
        layout.addLayout(search_layout)

        action_bar = QFrame()
        action_bar.setObjectName("actionBar")
        actions_layout = QHBoxLayout(action_bar)
        actions_layout.setContentsMargins(10, 5, 10, 5)
        actions_layout.setSpacing(8)
        window.btn_marcar = QPushButton(tr("home_marcar_todo"))
        window.btn_marcar.setFlat(True)
        window.btn_marcar.clicked.connect(window.toggle_all)
        actions_layout.addWidget(window.btn_marcar)
        actions_layout.addWidget(_separator())
        actions_layout.addWidget(QLabel(tr("home_formato_label")))
        window.combo_formato = QComboBox()
        window.combo_formato.addItems(["mp3", "m4a"])
        formato = obtener_ultimo_formato()
        if formato in ("mp3", "m4a"):
            window.combo_formato.setCurrentText(formato)
        window.combo_formato.currentTextChanged.connect(window.cambiar_formato)
        window.combo_formato.setFixedWidth(92)
        actions_layout.addWidget(window.combo_formato)
        actions_layout.addWidget(_separator())
        window.chk_descargar_lrc = QCheckBox("Descargar .LRC")
        window.chk_descargar_lrc.setCursor(Qt.CursorShape.PointingHandCursor)
        _lrc_settings = QSettings("MeiPlayer", "MeiPlayer")
        _lrc_raw = _lrc_settings.value("download_with_lrc", True)
        _lrc_enabled = (
            _lrc_raw.strip().lower() in ("1", "true", "yes", "on")
            if isinstance(_lrc_raw, str)
            else bool(_lrc_raw)
        )
        window.chk_descargar_lrc.setChecked(_lrc_enabled)
        window.chk_descargar_lrc.setStyleSheet("QCheckBox{background:transparent;padding:0 4px;}")

        def _save_lrc_pref(checked: bool) -> None:
            s = QSettings("MeiPlayer", "MeiPlayer")
            s.setValue("download_with_lrc", bool(checked))
            s.sync()

        window.chk_descargar_lrc.toggled.connect(_save_lrc_pref)
        actions_layout.addWidget(window.chk_descargar_lrc)
        actions_layout.addWidget(_separator())
        window.btn_descargar = QPushButton(tr("home_descargar_sel"))
        window.btn_descargar.setFlat(True)
        window.btn_descargar.clicked.connect(window.iniciar_descarga)
        actions_layout.addWidget(window.btn_descargar)
        actions_layout.addWidget(_separator())
        window.btn_pausar = QPushButton(tr("btn_pausar"))
        window.btn_pausar.setFlat(True)
        window.btn_pausar.setEnabled(False)
        window.btn_pausar.clicked.connect(window.toggle_pausa)
        actions_layout.addWidget(window.btn_pausar)
        window.btn_detener = QPushButton(tr("btn_detener"))
        window.btn_detener.setFlat(True)
        window.btn_detener.setEnabled(False)
        window.btn_detener.clicked.connect(window.detener_descarga)
        actions_layout.addWidget(window.btn_detener)
        window.btn_limpiar.setFlat(True)
        actions_layout.addWidget(window.btn_limpiar)
        actions_layout.addStretch()
        window.lbl_estado_der = QLabel("")
        window.lbl_estado_der.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        status_layout = QHBoxLayout()
        window.lbl_estado_izq = QLabel(tr("home_estado_listo"))
        status_layout.addWidget(window.lbl_estado_izq)
        status_layout.addStretch()
        status_layout.addWidget(window.lbl_estado_der)
        layout.addWidget(action_bar)
        layout.addLayout(status_layout)

        song_panel = QFrame()
        song_panel.setObjectName("songPanel")
        song_panel_layout = QVBoxLayout(song_panel)
        song_panel_layout.setContentsMargins(0, 0, 0, 4)
        song_panel_layout.setSpacing(0)
        list_header = QHBoxLayout()
        list_header.setContentsMargins(14, 8, 14, 6)
        window.lbl_lista_header = QLabel(tr("home_lista_header"))
        window.lbl_lista_header.setStyleSheet(
            "font-weight: 700; font-size: 11pt; background: transparent;"
        )
        window.lbl_lista_count = QLabel("")
        list_header.addWidget(window.lbl_lista_header)
        list_header.addStretch()
        list_header.addWidget(window.lbl_lista_count)
        song_panel_layout.addLayout(list_header)
        window.list_view = QListView()
        window.list_view.setMouseTracking(True)
        window.list_view.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection
        )
        window.list_view.setVerticalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        window.list_view.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        window.list_view.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        window.list_view.setUniformItemSizes(True)
        window.model = SongListModel(window)
        window.list_view.setModel(window.model)
        window.delegate = SongDelegate(window._request_cover, window.list_view)
        window.list_view.setItemDelegate(window.delegate)
        song_panel_layout.addWidget(window.list_view, 1)
        layout.addWidget(song_panel, 1)
        window.scrollbar = window.list_view.verticalScrollBar()
        window.download_stack.addWidget(url_page)

        # [1] Sub-vista: Búsqueda web
        window.web_search_view = WebSearchView(download_page)
        window.web_search_view.download_song_requested.connect(
            window.descargar_resultado_web
        )
        window.download_stack.addWidget(window.web_search_view)

        # [2] Sub-vista: Historial integrado
        window.download_history_view = DownloadHistoryView(
            window.download_history_service,
            download_page,
        )
        window.download_history_view.redownload_requested.connect(
            window.redescargar_desde_historial
        )
        window.download_stack.addWidget(window.download_history_view)

        def _switch_download_mode(idx: int):
            if idx != 1:
                window.web_search_view.stop_preview()
            window.download_stack.setCurrentIndex(idx)
            if idx == 2:
                window.download_history_view.refresh()

        window.download_mode_group.idClicked.connect(_switch_download_mode)
        window.btn_dl_mode_url.setChecked(True)
        window.download_stack.setCurrentIndex(0)

        dl_root.addWidget(window.download_stack, 1)
        window.page_stack.addWidget(download_page)

        window.reportes_page = ReportesPage()
        window.page_stack.addWidget(window.reportes_page)
        window.temas_page = TemasPage()
        window.temas_page.aplicar_tema_solicitado.connect(
            window.seleccionar_tema
        )
        window.temas_page.rgb_personalizado_solicitado.connect(
            window.aplicar_rgb_personalizado
        )
        window.temas_page.rgb_restablecer_solicitado.connect(
            window.restablecer_rgb_personalizado
        )
        window.page_stack.addWidget(window.temas_page)
        window.configuracion_page = ConfiguracionPage(
            theme_id=theme_manager.current_theme_id,
            spotify_mode=window.downloader_sp.mode,
        )
        window.configuracion_page.cambiar_api_solicitado.connect(
            window.cambiar_api_keys
        )
        window.configuracion_page.modo_spotify_solicitado.connect(
            window.cambiar_modo_spotify
        )
        window.configuracion_page.idioma_solicitado.connect(
            window.cambiar_idioma
        )
        window.page_stack.addWidget(window.configuracion_page)
        window.apoyar_page = ApoyarPage()
        window.page_stack.addWidget(window.apoyar_page)

        content_container = QWidget()
        content_layout = QVBoxLayout(content_container)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        content_layout.addWidget(window.page_stack, 1)
        window.content_layout = content_layout
        window.root_layout = root_layout

        root_layout.addWidget(content_container, 1)
        window.nav_buttons[0].setChecked(True)
        window._actualizar_reportes()

        self._refresh_theme_styles()
        live_theme_bus.theme_changed.connect(self._refresh_theme_styles)

    def _refresh_theme_styles(self, _theme_id: str = "") -> None:
        window = self.window
        switcher_css = (
            f"QPushButton {{ background: {THEME_DARK['field']}; color: {THEME_DARK['foreground']}; "
            f"border: 1px solid {THEME_DARK['outline']}; border-radius: 8px; padding: 7px 16px; font-weight: 600; }}"
            f"QPushButton:hover {{ background: {THEME_DARK['hover']}; }}"
            f"QPushButton:checked {{ background: {THEME_DARK['accent']}; color: {THEME_DARK['accent_foreground']}; "
            f"border-color: {THEME_DARK['accent']}; }}"
        )
        for btn in (window.btn_dl_mode_url, window.btn_dl_mode_web, window.btn_dl_mode_history):
            btn.setStyleSheet(switcher_css)

        logo_icon = theme_manager.current_theme.logo_decoration
        logo_color = (
            THEME_DARK["foreground"]
            if logo_icon == "flower"
            else THEME_DARK["accent"]
        )
        ornament_pm = make_icon(logo_icon, THEME_DARK["accent"]).pixmap(QSize(62, 62))
        window._ornament_before.setPixmap(ornament_pm)
        window._ornament_after.setPixmap(ornament_pm)
        window._logo_label.setStyleSheet(
            f"color: {logo_color}; "
            f"font-family: '{window._logo_font.family()}';"
            f"font-size: {min(window._logo_font.pointSize(), 34)}pt; font-weight: bold; background: transparent;"
        )
        window._subtitle_label.setStyleSheet(
            f"color: {THEME_DARK['subtitle']}; font-size: 11pt; background: transparent;"
        )
        window.lbl_estado_izq.setStyleSheet(
            f"color: {THEME_DARK['secondary']}; background: transparent;"
        )
        window.lbl_estado_der.setStyleSheet(
            f"color: {THEME_DARK['secondary']}; background: transparent;"
        )
        window.lbl_lista_count.setStyleSheet(
            f"color: {THEME_DARK['secondary']}; background: transparent;"
        )

        window.btn_buscar.setIcon(make_icon("search", THEME_DARK["accent_foreground"]))
        window.btn_limpiar.setIcon(make_icon("trash"))
        window.btn_marcar.setIcon(make_icon("check"))
        window.btn_descargar.setIcon(make_icon("download"))
        window.btn_pausar.setIcon(make_icon("pause"))
        window.btn_detener.setIcon(make_icon("stop"))
        window._exit_button.setIcon(make_icon("exit"))
        if hasattr(window, "_sidebar_brand_label"):
            window._sidebar_brand_label.setStyleSheet(
                f"color: {THEME_DARK['foreground']}; background: transparent; padding: 2px 10px 14px 10px;"
            )
        for btn, icon_name in window._nav_icon_names:
            btn.setIcon(make_icon(icon_name))
        window.list_view.viewport().update()


def _separator():
    separator = QFrame()
    separator.setFrameShape(QFrame.Shape.VLine)
    separator.setStyleSheet(f"color: {THEME_DARK['outline']};")
    return separator


def make_icon(name, color=None):
    if name == "kofi":
        icon_path = resource_path(
            os.path.join("recursos", "kofi", "kofi_symbol.png")
        )
        pixmap = QPixmap(icon_path)
        if pixmap.isNull():
            raise OSError(f"No se pudo cargar el símbolo de Ko-fi: {icon_path}")
        return QIcon(pixmap)

    scale = 2 if name in ("music", "flower") else 1
    pixmap = QPixmap(24 * scale, 24 * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(scale, scale)
    painter.setPen(
        QPen(
            QColor(color or THEME_DARK["icon"]),
            2,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin,
        )
    )
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if name == "explore":
        painter.drawEllipse(QRectF(3, 3, 18, 18))
        needle = QPainterPath()
        needle.moveTo(15.5, 8.5)
        needle.lineTo(13.5, 13.5)
        needle.lineTo(8.5, 15.5)
        needle.lineTo(10.5, 10.5)
        needle.closeSubpath()
        painter.drawPath(needle)
    elif name == "home":
        path = QPainterPath()
        path.moveTo(3, 11)
        path.lineTo(12, 4)
        path.lineTo(21, 11)
        path.moveTo(6, 10)
        path.lineTo(6, 20)
        path.lineTo(18, 20)
        path.lineTo(18, 10)
        painter.drawPath(path)
        painter.drawRect(QRect(10, 14, 4, 6))
    elif name == "history":
        painter.drawEllipse(QRectF(3, 3, 18, 18))
        painter.drawLine(12, 7, 12, 12)
        painter.drawLine(12, 12, 16, 14)
    elif name == "settings":
        painter.drawEllipse(QRectF(8, 8, 8, 8))
        painter.drawEllipse(QRectF(10.5, 10.5, 3, 3))
        for x1, y1, x2, y2 in (
            (12, 2, 12, 6),
            (12, 18, 12, 22),
            (2, 12, 6, 12),
            (18, 12, 22, 12),
            (4.9, 4.9, 7.7, 7.7),
            (16.3, 16.3, 19.1, 19.1),
            (4.9, 19.1, 7.7, 16.3),
            (16.3, 7.7, 19.1, 4.9),
        ):
            painter.drawLine(x1, y1, x2, y2)
    elif name == "palette":
        painter.drawEllipse(QRectF(3, 3, 18, 18))
        for x, y in ((8, 8), (15, 7), (17, 13), (11, 17)):
            painter.drawEllipse(QRectF(x - 1.5, y - 1.5, 3, 3))
    elif name == "exit":
        painter.drawRoundedRect(QRectF(3, 3, 11, 18), 2, 2)
        painter.drawLine(10, 12, 21, 12)
        painter.drawLine(17, 8, 21, 12)
        painter.drawLine(17, 16, 21, 12)
    elif name == "info":
        painter.drawEllipse(QRectF(3, 3, 18, 18))
        painter.drawLine(12, 11, 12, 17)
        painter.drawPoint(12, 7)
    elif name == "report":
        painter.drawRoundedRect(QRectF(4, 3, 16, 18), 2, 2)
        painter.drawLine(8, 8, 16, 8)
        painter.drawLine(8, 12, 16, 12)
        painter.drawLine(8, 16, 13, 16)
    elif name == "search":
        painter.drawEllipse(QRectF(3, 3, 13, 13))
        painter.drawLine(15, 15, 21, 21)
    elif name == "trash":
        painter.drawLine(4, 6, 20, 6)
        painter.drawLine(9, 3, 15, 3)
        painter.drawRoundedRect(QRectF(6, 7, 12, 14), 2, 2)
        painter.drawLine(10, 10, 10, 18)
        painter.drawLine(14, 10, 14, 18)
    elif name == "check":
        painter.drawLine(4, 12, 10, 18)
        painter.drawLine(10, 18, 20, 6)
    elif name == "download":
        painter.drawLine(12, 3, 12, 15)
        painter.drawLine(7, 10, 12, 15)
        painter.drawLine(12, 15, 17, 10)
        painter.drawLine(4, 19, 20, 19)
        painter.drawLine(4, 19, 4, 16)
        painter.drawLine(20, 19, 20, 16)
    elif name == "pause":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color or THEME_DARK["icon"]))
        painter.drawRoundedRect(QRectF(6, 4, 4, 16), 1, 1)
        painter.drawRoundedRect(QRectF(14, 4, 4, 16), 1, 1)
    elif name == "stop":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color or THEME_DARK["icon"]))
        painter.drawRoundedRect(QRectF(5, 5, 14, 14), 2, 2)
    elif name == "music":
        painter.setPen(
            QPen(
                QColor(color or THEME_DARK["icon"]),
                2.8,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )
        painter.drawLine(13, 5, 20, 3)
        painter.drawLine(13, 5, 13, 17)
        painter.drawLine(20, 3, 20, 14)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color or THEME_DARK["icon"]))
        painter.drawEllipse(QRectF(7, 14, 7, 6))
        painter.drawEllipse(QRectF(14, 11, 7, 6))
    elif name == "flower":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color or THEME_DARK["accent"]))
        for x, y in (
            (12, 4),
            (18, 8),
            (16, 15),
            (8, 15),
            (6, 8),
        ):
            painter.drawEllipse(QRectF(x - 3, y - 3, 6, 6))
        painter.setBrush(QColor(THEME_DARK["foreground"]))
        painter.drawEllipse(QRectF(10.5, 10.5, 3, 3))

    painter.end()
    return QIcon(pixmap)