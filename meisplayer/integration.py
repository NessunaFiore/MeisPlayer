"""Integra reproductor, mini barra persistente, menú contextual, temas, Liquid Glass y Explorar."""

import logging
import os
import shutil

from PySide6.QtCore import QEvent, QObject, QSize, QTimer, Qt
from PySide6.QtGui import QAction, QColor, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from Conf_idioma.idioma_manager import obtener_idioma
from meisplayer.core.app_updater import AppUpdaterService
from meisplayer.core.paths import app_data_dir, covers_dir, lyrics_cache_dir
from meisplayer.core.windows_startup import WindowsStartupService
from meisplayer.core.ytdlp_updater import YtDlpUpdaterService
from meisplayer.integrations import DiscordPresenceService
from meisplayer.integrations.youtube_auth import youtube_auth_service
from meisplayer.library import TrackInfo, read_track
from meisplayer.player.stream_resolver import stream_resolver
from meisplayer.streaming.registry import provider_registry
from meisplayer.ui.context_menu import ContextMenuService, MenuSource
from meisplayer.ui.explore_page import ExplorePage
from meisplayer.ui.icons import load_resource_pixmap, make_player_icon, theme_color
from meisplayer.ui.navigation.right_drawer import RightSideDrawer
from meisplayer.ui.persistent_mini_player import PersistentMiniPlayerBar
from meisplayer.ui.player_page import PlayerPage
from meisplayer.ui.strings import t
from meisplayer.ui.theme.glass_engine import liquid_glass_engine
from meisplayer.ui.theme.palette import live_theme_bus
from meisplayer.ui.theme.responsive_layout import sidebar_width_for_window
from meisplayer.ui.toggle_switch import ToggleSwitch
from meisplayer.ui.youtube_login_dialog import YouTubeLoginDialog
from meisplayer.ui.youtube_playlists_dialog import YouTubePlaylistsDialog
from meisplayer.windows_media import WindowsMediaBridge
from ui.styles import obtener_ruta_cache

log = logging.getLogger("meisplayer")

_STARTUP_STRINGS = {
    "esp": {
        "section": "Inicio del sistema",
        "label": "Abrir la app al iniciar Windows",
        "error_title": "Error de inicio automático",
        "error_msg": "No se pudo actualizar el inicio con Windows: {error}",
    },
    "eng": {
        "section": "System startup",
        "label": "Open the app when Windows starts",
        "error_title": "Startup error",
        "error_msg": "Could not update Windows startup setting: {error}",
    },
    "prt": {
        "section": "Inicialização do sistema",
        "label": "Abrir o app ao iniciar o Windows",
        "error_title": "Erro de inicialização",
        "error_msg": "Não foi possível atualizar a inicialização com o Windows: {error}",
    },
    "itl": {
        "section": "Avvio del sistema",
        "label": "Apri l'app all'avvio di Windows",
        "error_title": "Errore di avvio",
        "error_msg": "Impossibile aggiornare l'avvio con Windows: {error}",
    },
}


def _startup_text(key: str, **kwargs) -> str:
    lang = obtener_idioma()
    table = _STARTUP_STRINGS.get(lang, _STARTUP_STRINGS["esp"])
    return table[key].format(**kwargs)


class _WindowResponsiveFilter(QObject):
    """Adapta el ancho del sidebar y botones de navegación al tamaño de la ventana."""

    def __init__(self, window, sidebar: QFrame, nav_buttons: list) -> None:
        super().__init__(window)
        self._window = window
        self._sidebar = sidebar
        self._nav_buttons = nav_buttons

    def eventFilter(self, watched, event) -> bool:
        if watched is self._window and event.type() == QEvent.Type.Resize:
            w = event.size().width()
            sb_w, btn_w = sidebar_width_for_window(w)
            if self._sidebar is not None:
                self._sidebar.setFixedWidth(sb_w)
            for btn in self._nav_buttons:
                btn.setFixedWidth(btn_w)
        return super().eventFilter(watched, event)


def _rewire_sidebar_and_explore(ventana, page: PlayerPage) -> tuple[QToolButton, ExplorePage]:
    """
    Configura el orden final de pestañas:
    1. Reproductor (índice 0)
    2. Descarga (índice 1)
    3. Explorar (índice 2)
    """
    stack = ventana.page_stack
    sidebar = ventana.findChild(QFrame, "sidebar")
    layout = sidebar.layout()

    # Offset 1 porque índice 0 del sidebar es el encabezado "Mei's Player"
    has_brand = getattr(ventana, "_sidebar_brand_label", None) is not None
    base_offset = 1 if has_brand else 0

    # Inserta Reproductor en posición 0 -> Descarga queda en posición 1
    stack.insertWidget(0, page)

    player_btn = QToolButton()
    player_btn.setText(f"  {t('nav')}")
    player_btn.setIcon(make_player_icon("nav", theme_color("icon", "#e6e6e6"), 18))
    player_btn.setIconSize(QSize(18, 18))
    player_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    player_btn.setObjectName("navButton")
    player_btn.setFixedSize(174, 40)
    player_btn.setCheckable(True)
    player_btn.setCursor(Qt.CursorShape.PointingHandCursor)

    ventana.nav_buttons.insert(0, player_btn)
    layout.insertWidget(base_offset + 0, player_btn, alignment=Qt.AlignmentFlag.AlignHCenter)

    # Explorar queda oculto y no accesible de momento
    ventana.explore_page = None
    ventana._explore_nav_btn = None

    for i, btn in enumerate(ventana.nav_buttons):
        if btn.receivers("2clicked()") > 0:
            btn.clicked.disconnect()
        ventana.nav_group.addButton(btn, i)
        ventana.nav_group.setId(btn, i)
        btn.clicked.connect(
            lambda _=False, b=btn: ventana._select_page(ventana.nav_buttons.index(b))
        )

    resp_filter = _WindowResponsiveFilter(ventana, sidebar, list(ventana.nav_buttons))
    ventana.installEventFilter(resp_filter)
    ventana._mei_responsive_filter = resp_filter

    ventana._select_page(0)
    return player_btn, None


def _setup_persistent_mini_player(
    ventana,
    page: PlayerPage,
) -> PersistentMiniPlayerBar | None:
    content_layout = getattr(ventana, "content_layout", None)
    if content_layout is None:
        return None

    mini_bar = PersistentMiniPlayerBar(ventana)
    content_layout.addWidget(mini_bar)

    # Columna derecha persistente (Cola / Letra), visible en todas las pestañas
    drawer = RightSideDrawer(page._cover_cache, page._thumb_worker.request, ventana)
    root_layout = getattr(ventana, "root_layout", None)
    if root_layout is not None:
        root_layout.addWidget(drawer)
    ventana.right_drawer = drawer

    def _sync_drawer_queue():
        cur = page.current_track()
        drawer.set_queue_tracks(page.queue.upcoming(), cur.path if cur else "")

    def _on_track(info, cover_bytes):
        if info is None:
            mini_bar.set_track(None, None, None)
            drawer.set_lyrics("", "", None, None)
            _sync_drawer_queue()
            return
        artist = info.artist or info.album_artist or ""
        mini_bar.set_track(info.title, artist, cover_bytes)
        drawer.set_lyrics(info.title, artist, page.lyrics_view._doc, cover_bytes)
        _sync_drawer_queue()

    mini_bar.play_pause_clicked.connect(page.toggle_play)
    mini_bar.prev_clicked.connect(page.prev_track)
    mini_bar.next_clicked.connect(page.next_track)
    mini_bar.shuffle_clicked.connect(page.toggle_shuffle)
    mini_bar.lyrics_clicked.connect(lambda: drawer.toggle_mode("lyrics"))
    mini_bar.queue_clicked.connect(lambda: drawer.toggle_mode("queue"))
    mini_bar.seek_requested.connect(page.engine.seek)
    mini_bar.dismiss_clicked.connect(page.engine.stop)
    mini_bar.open_player_clicked.connect(
        lambda: ventana._select_page(ventana.page_stack.indexOf(page))
    )
    mini_bar.context_menu_requested.connect(
        lambda pos: page._open_current_track_menu(pos, MenuSource.MINI_PLAYER)
    )
    mini_bar.favorite_clicked.connect(page._toggle_current_favorite)
    mini_bar.floating_window_clicked.connect(page.toggle_mini_player)

    def _sync_mini_favorite(*_args):
        cur_t = page.current_track()
        mini_bar.set_favorite(bool(cur_t is not None and page.favorites_service.contiene(cur_t)))

    page.favorites_service.changed.connect(_sync_mini_favorite)
    page.track_changed.connect(_sync_mini_favorite)
    _sync_mini_favorite()

    # Botón Cola del reproductor principal también despliega la columna derecha
    if page.btn_queue_jump.receivers("2clicked()") > 0:
        page.btn_queue_jump.clicked.disconnect()
    page.btn_queue_jump.clicked.connect(lambda: drawer.toggle_mode("queue"))

    page._thumb_worker.ready.connect(lambda _k="": drawer.queue_view.viewport().update())
    drawer.queue_track_activated.connect(page._play_upcoming_row)
    drawer.queue_context_menu_requested.connect(
        lambda row, gpos: (
            page._open_track_menu(
                page.queue.upcoming()[row], gpos, MenuSource.QUEUE
            )
            if 0 <= row < len(page.queue.upcoming())
            else None
        )
    )
    drawer.lyric_seek_requested.connect(page.engine.seek)
    drawer.visibility_changed.connect(mini_bar.set_drawer_state)

    orig_toggle_shuffle = page.toggle_shuffle

    def _toggle_shuffle_and_sync():
        orig_toggle_shuffle()
        mini_bar.set_shuffle(page.queue.shuffle)
        _sync_drawer_queue()

    page.toggle_shuffle = _toggle_shuffle_and_sync
    if page.btn_shuffle.receivers("2clicked()") > 0:
        page.btn_shuffle.clicked.disconnect()
    page.btn_shuffle.clicked.connect(page.toggle_shuffle)

    page.track_changed.connect(_on_track)
    page.playing_changed.connect(mini_bar.set_playing)
    page.engine.position_changed.connect(
        lambda ms: (
            mini_bar.set_position(ms, page.engine.duration_ms()),
            drawer.update_lyric_position(ms + page.lyrics_view._live_offset_ms),
        )
    )
    page.engine.duration_changed.connect(
        lambda dur: mini_bar.set_position(page.engine.position_ms(), dur)
    )

    def _on_page_changed(_idx: int):
        mini_bar.set_on_player_tab(ventana.page_stack.currentWidget() is page)

    ventana.page_stack.currentChanged.connect(_on_page_changed)

    mini_bar.set_shuffle(page.queue.shuffle)
    cur = page.current_track()
    if cur is not None:
        mini_bar.set_track(
            cur.title,
            cur.artist or cur.album_artist or "",
            page._current_cover_bytes,
        )
        mini_bar.set_playing(page.engine.is_playing)
        drawer.set_lyrics(
            cur.title,
            cur.artist or cur.album_artist or "",
            page.lyrics_view._doc,
            page._current_cover_bytes,
        )
        _sync_drawer_queue()
    mini_bar.set_on_player_tab(ventana.page_stack.currentWidget() is page)

    ventana.persistent_mini_player = mini_bar
    return mini_bar


def _setup_live_theme_updates(
    ventana,
    page: PlayerPage,
    player_nav_btn: QToolButton,
    mini_bar: PersistentMiniPlayerBar | None,
) -> None:
    def _apply_live(_arg1=None, _arg2=None) -> None:
        accent = theme_color("accent", "#e879b9")
        accent_fg = theme_color("accent_foreground", "#141414")
        fg = theme_color("foreground", "#ffffff")
        secondary = theme_color("secondary", "#b0a4bd")
        outline = theme_color("outline", "#3a2d47")
        field = theme_color("field", "#281f33")
        hover = theme_color("hover", "#2d2238")

        player_nav_btn.setIcon(make_player_icon("nav", theme_color("icon", "#e6e6e6"), 22))
        explore_btn = getattr(ventana, "_explore_nav_btn", None)
        if explore_btn is not None:
            explore_btn.setIcon(make_player_icon("nav", theme_color("icon", "#e6e6e6"), 22))

        page.btn_play.setStyleSheet(
            f"QPushButton{{background:{accent};color:{accent_fg};border:none;border-radius:19px;}}"
            "QPushButton:hover{opacity:0.9;}"
        )
        slider_css = page._slider_css()
        page.seek.setStyleSheet(slider_css)
        page.volume.setStyleSheet(slider_css)
        page.lbl_title.setStyleSheet(f"color:{fg};background:transparent;")
        page.lbl_artist.setStyleSheet(f"color:{secondary};background:transparent;")
        page.lbl_detail_title.setStyleSheet(f"color:{fg};background:transparent;")

        page.btn_new_playlist.setStyleSheet(
            f"QPushButton{{background:{accent};color:{accent_fg};border:none;"
            "border-radius:7px;padding:5px 12px;font-weight:700;}"
        )
        bottom_btn_css = (
            f"QPushButton{{background:{field};color:{fg};"
            f"border:1px solid {outline};border-radius:8px;padding:6px 12px;}}"
            f"QPushButton:hover{{background:{hover};}}"
            f"QPushButton:checked{{background:{hover};border-color:{accent};}}"
        )
        for b in (
            page.btn_sub_songs,
            page.btn_sub_albums,
            page.btn_sub_artists,
            page.btn_folder,
            page.btn_files,
        ):
            b.setStyleSheet(bottom_btn_css)

        page.search_edit.setStyleSheet(
            f"QLineEdit{{background:{field};color:{fg};"
            f"border:1px solid {outline};border-radius:8px;padding:5px 10px;}}"
        )
        page._refresh_control_icons()
        page.update()

        for view in (
            page.songs_view,
            page.albums_grid,
            page.album_tracks_view,
            page.artists_grid,
            page.artist_tracks_view,
            page.queue_view,
        ):
            view.viewport().update()

        if mini_bar is not None:
            mini_bar.apply_theme()

        hist_view = getattr(ventana, "download_history_view", None)
        if hist_view is not None:
            hist_view.lbl_summary.setStyleSheet(f"color: {secondary}; background: transparent;")
            hist_view.refresh()

        web_view = getattr(ventana, "web_search_view", None)
        if web_view is not None:
            web_view.lbl_status.setStyleSheet(f"color: {secondary}; background: transparent;")

    live_theme_bus.theme_changed.connect(_apply_live)
    liquid_glass_engine.glass_changed.connect(_apply_live)


def _setup_tray_and_notifications(ventana, page: PlayerPage) -> None:
    tray = getattr(ventana, "tray_icon", None)
    if tray is None:
        return

    menu = QMenu(ventana)
    act_show = getattr(ventana, "action_show", None)
    if act_show is not None:
        menu.addAction(act_show)
    else:
        a = QAction("Abrir", ventana)
        a.triggered.connect(ventana.mostrar_ventana)
        menu.addAction(a)

    menu.addSeparator()
    act_prev = QAction(t("tray_prev"), ventana)
    act_prev.triggered.connect(page.prev_track)
    menu.addAction(act_prev)

    act_play = QAction(t("tray_play"), ventana)
    act_play.triggered.connect(page.toggle_play)
    menu.addAction(act_play)

    act_next = QAction(t("tray_next"), ventana)
    act_next.triggered.connect(page.next_track)
    menu.addAction(act_next)

    menu.addSeparator()
    act_exit = QAction("Salir", ventana)
    if hasattr(ventana, "salir_programa"):
        act_exit.triggered.connect(ventana.salir_programa)
    menu.addAction(act_exit)

    tray.setContextMenu(menu)
    ventana._player_tray_menu = menu

    def _sync_play_label(playing: bool):
        act_play.setText(t("tray_pause") if playing else t("tray_play"))

    page.playing_changed.connect(_sync_play_label)

    orig_notify = getattr(ventana, "notificar_minimizado", None)

    def _custom_notify():
        cur = page.current_track()
        if page.engine.is_playing and cur is not None:
            cover = page.current_notification_cover()
            icon = cover if (cover and os.path.isfile(cover)) else getattr(ventana, "icon_path", "")
            try:
                from winotify import Notification, audio

                n = Notification(
                    app_id=ventana.windowTitle() or "Mei's Player",
                    title=cur.artist or ventana.windowTitle() or "Mei's Player",
                    msg=t("tray_now_playing", title=cur.title),
                    icon=icon,
                )
                n.set_audio(audio.Default, loop=False)
                n.show()
                return
            except Exception:
                log.debug("winotify falló con portada; usando fallback", exc_info=True)
        if orig_notify is not None:
            orig_notify()

    ventana.notificar_minimizado = _custom_notify


def _discord_icon_pixmap(size: int = 22) -> QPixmap:
    import sys

    candidates = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", "")
        if meipass:
            candidates.append(os.path.join(meipass, "recursos", "Discord", "Discord-Symbol-Black.png"))
        candidates.append(os.path.join(os.path.dirname(sys.executable), "recursos", "Discord", "Discord-Symbol-Black.png"))
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates.append(os.path.join(root, "recursos", "Discord", "Discord-Symbol-Black.png"))

    for path in candidates:
        if os.path.isfile(path):
            pm = QPixmap(path)
            if not pm.isNull():
                scaled = pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                tinted = QPixmap(scaled.size())
                tinted.fill(Qt.GlobalColor.transparent)
                p = QPainter(tinted)
                p.drawPixmap(0, 0, scaled)
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
                p.fillRect(tinted.rect(), QColor(theme_color("icon", "#e6e6e6")))
                p.end()
                return tinted
    return QPixmap()


def _setup_discord(ventana, page: PlayerPage):
    discord = DiscordPresenceService(store=page.store, parent=ventana)

    def _on_track(info, _cover):
        if info is None:
            discord.clear()
            return
        discord.update_track(
            title=info.title,
            artist=info.artist or info.album_artist,
            album=info.album,
            duration_s=info.duration_s,
            position_s=page.engine.position_ms() / 1000.0,
            playing=page.engine.is_playing,
        )

    def _on_playing(playing: bool):
        discord.update_playback(playing, page.engine.position_ms() / 1000.0)

    def _on_seek(ms: int):
        discord.update_playback(page.engine.is_playing, ms / 1000.0)

    page.track_changed.connect(_on_track)
    page.playing_changed.connect(_on_playing)
    page.seeked.connect(_on_seek)
    page.lyrics_view.seek_requested.connect(_on_seek)

    cur = page.current_track()
    if cur is not None and page.engine.is_playing:
        _on_track(cur, None)

    cfg = getattr(ventana, "configuracion_page", None)
    if cfg is not None:
        head = QWidget(cfg)
        head.setStyleSheet("background: transparent;")
        hl = QVBoxLayout(head)
        hl.setContentsMargins(0, 0, 0, 4)
        hl.setSpacing(6)

        lbl_head = QLabel(t("discord_share_title"), head)
        lbl_head.setStyleSheet("font-weight: bold; background: transparent;")
        hl.addWidget(lbl_head)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        pm = _discord_icon_pixmap(20)
        if not pm.isNull():
            ico = QLabel(head)
            ico.setPixmap(pm)
            ico.setStyleSheet("background: transparent;")
            row.addWidget(ico)
        lbl_toggle = QLabel(t("discord_enable"), head)
        lbl_toggle.setStyleSheet("background: transparent;")
        row.addWidget(lbl_toggle)

        switch = ToggleSwitch(checked=discord.enabled, parent=head)
        switch.toggled.connect(discord.set_enabled)
        row.addWidget(switch)
        row.addStretch(1)
        hl.addLayout(row)

        if hasattr(cfg, "add_integration_widget"):
            cfg.add_integration_widget(head)
        elif cfg.layout() is not None:
            cfg.layout().insertWidget(2, head)

    ventana._discord_service = discord
    return discord


def _setup_windows_startup(ventana, page: PlayerPage) -> WindowsStartupService:
    startup_service = WindowsStartupService(store=page.store)
    cfg = getattr(ventana, "configuracion_page", None)
    if cfg is not None:
        block = QWidget(cfg)
        block.setStyleSheet("background: transparent;")
        bl = QVBoxLayout(block)
        bl.setContentsMargins(0, 0, 0, 4)
        bl.setSpacing(6)

        lbl_section = QLabel(_startup_text("section"), block)
        lbl_section.setStyleSheet("font-weight: bold; background: transparent;")
        bl.addWidget(lbl_section)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        win_pm = load_resource_pixmap(
            os.path.join("recursos", "windows-platform-logo.png"),
            size=18,
            tint_color=theme_color("icon", "#e6e6e6"),
        )
        if not win_pm.isNull():
            lbl_win_ico = QLabel(block)
            lbl_win_ico.setPixmap(win_pm)
            lbl_win_ico.setStyleSheet("background: transparent;")
            row.addWidget(lbl_win_ico)

        lbl_toggle = QLabel(_startup_text("label"), block)
        lbl_toggle.setStyleSheet("background: transparent;")
        row.addWidget(lbl_toggle)

        switch = ToggleSwitch(checked=startup_service.is_enabled(), parent=block)
        switch.setEnabled(startup_service.is_supported)

        def _on_toggled(checked: bool):
            try:
                startup_service.set_enabled(checked)
            except OSError as error:
                switch.blockSignals(True)
                switch.setChecked(startup_service.is_enabled())
                switch.blockSignals(False)
                QMessageBox.warning(
                    ventana,
                    _startup_text("error_title"),
                    _startup_text("error_msg", error=error),
                )

        switch.toggled.connect(_on_toggled)
        row.addWidget(switch)
        row.addStretch(1)
        bl.addLayout(row)

        if hasattr(cfg, "add_integration_widget"):
            cfg.add_integration_widget(block)
        elif cfg.layout() is not None:
            cfg.layout().insertWidget(3, block)

    ventana._windows_startup_service = startup_service
    return startup_service


def _setup_ytdlp_updater(ventana, page: PlayerPage) -> YtDlpUpdaterService:
    updater = YtDlpUpdaterService(store=page.store, parent=ventana)
    ventana.ytdlp_updater = updater

    cfg = getattr(ventana, "configuracion_page", None)
    if cfg is not None:
        block = QWidget(cfg)
        block.setStyleSheet("background: transparent;")
        bl = QVBoxLayout(block)
        bl.setContentsMargins(0, 6, 0, 6)
        bl.setSpacing(6)

        lbl_title = QLabel("yt-dlp", block)
        lbl_title.setStyleSheet("font-weight: bold; background: transparent;")
        bl.addWidget(lbl_title)

        lbl_version = QLabel(
            f"Versión instalada: {updater.get_installed_version()}",
            block,
        )
        lbl_version.setStyleSheet(
            f"color: {theme_color('secondary', '#b0a4bd')}; background: transparent;"
        )
        bl.addWidget(lbl_version)

        row_auto = QHBoxLayout()
        row_auto.setContentsMargins(0, 0, 0, 0)
        row_auto.setSpacing(8)
        lbl_auto = QLabel("Actualizar yt-dlp automáticamente", block)
        lbl_auto.setStyleSheet("background: transparent;")
        row_auto.addWidget(lbl_auto)

        sw_auto = ToggleSwitch(checked=updater.auto_update_enabled(), parent=block)
        sw_auto.toggled.connect(updater.set_auto_update_enabled)
        row_auto.addWidget(sw_auto)
        row_auto.addStretch(1)
        bl.addLayout(row_auto)

        row_btn = QHBoxLayout()
        row_btn.setContentsMargins(0, 0, 0, 0)
        row_btn.setSpacing(10)
        btn_check = QPushButton("Buscar actualización ahora", block)
        btn_check.setCursor(Qt.CursorShape.PointingHandCursor)
        lbl_status = QLabel("", block)
        lbl_status.setStyleSheet(
            f"color: {theme_color('secondary', '#b0a4bd')}; background: transparent;"
        )
        row_btn.addWidget(btn_check)
        row_btn.addWidget(lbl_status, 1)
        bl.addLayout(row_btn)

        def _start_manual_check():
            btn_check.setEnabled(False)
            lbl_status.setText("Comprobando...")
            updater.check_now_async(auto_apply=True)

        def _on_progress(msg: str):
            lbl_status.setText(msg)

        def _on_finished(_updated: bool, version: str, message: str):
            btn_check.setEnabled(True)
            lbl_version.setText(f"Versión instalada: {version}")
            lbl_status.setText(message)

        btn_check.clicked.connect(_start_manual_check)
        updater.progress_changed.connect(_on_progress)
        updater.check_finished.connect(_on_finished)

        if hasattr(cfg, "add_integration_widget"):
            cfg.add_integration_widget(block)

    QTimer.singleShot(3500, updater.check_in_background_if_due)
    return updater


def _setup_app_updater(ventana) -> AppUpdaterService:
    app_updater = AppUpdaterService(parent=ventana)
    ventana.app_updater = app_updater

    cfg = getattr(ventana, "configuracion_page", None)
    if cfg is not None:
        block = QFrame(cfg)
        block.setObjectName("songPanel")
        bl = QVBoxLayout(block)
        bl.setContentsMargins(14, 12, 14, 12)
        bl.setSpacing(6)

        lbl_title = QLabel("Actualizaciones de Mei's Player", block)
        lbl_title.setStyleSheet("font-size: 11pt; font-weight: bold; background: transparent;")
        bl.addWidget(lbl_title)

        lbl_version = QLabel(
            f"Versión instalada: {app_updater.current_version}",
            block,
        )
        lbl_version.setStyleSheet(
            f"color: {theme_color('secondary', '#b0a4bd')}; background: transparent;"
        )
        bl.addWidget(lbl_version)

        row_auto = QHBoxLayout()
        row_auto.setContentsMargins(0, 0, 0, 0)
        row_auto.setSpacing(8)
        lbl_auto = QLabel("Comprobar actualizaciones automáticamente", block)
        lbl_auto.setStyleSheet("background: transparent;")
        row_auto.addWidget(lbl_auto)

        sw_auto = ToggleSwitch(checked=app_updater.auto_update_enabled(), parent=block)
        sw_auto.toggled.connect(app_updater.set_auto_update_enabled)
        row_auto.addWidget(sw_auto)
        row_auto.addStretch(1)
        bl.addLayout(row_auto)

        row_btn = QHBoxLayout()
        row_btn.setContentsMargins(0, 2, 0, 0)
        row_btn.setSpacing(10)
        btn_check = QPushButton("Buscar actualización de la app", block)
        btn_check.setCursor(Qt.CursorShape.PointingHandCursor)
        lbl_status = QLabel("", block)
        lbl_status.setWordWrap(True)
        lbl_status.setStyleSheet(
            f"color: {theme_color('secondary', '#b0a4bd')}; background: transparent;"
        )
        row_btn.addWidget(btn_check)
        row_btn.addWidget(lbl_status, 1)
        bl.addLayout(row_btn)

        progress_bar = QProgressBar(block)
        progress_bar.setRange(0, 100)
        progress_bar.setFixedHeight(8)
        progress_bar.setTextVisible(False)
        progress_bar.setVisible(False)
        bl.addWidget(progress_bar)

        manual_trigger = {"active": False}

        def _start_manual_check():
            manual_trigger["active"] = True
            btn_check.setEnabled(False)
            progress_bar.setValue(0)
            progress_bar.setVisible(False)
            lbl_status.setText("Comprobando última versión en GitHub...")
            app_updater.check_now_async(auto_install=True)

        def _on_progress(pct: int, msg: str):
            lbl_status.setText(msg)
            if pct > 0:
                progress_bar.setVisible(True)
                progress_bar.setValue(max(0, min(100, int(pct))))

        def _on_check_finished(available: bool, info, msg: str):
            btn_check.setEnabled(True)
            progress_bar.setVisible(False)
            lbl_status.setText(msg)
            if available and info is not None and info.download_url and not manual_trigger["active"]:
                ans = QMessageBox.question(
                    ventana,
                    "Actualización disponible",
                    f"Hay una nueva versión de Mei's Player ({info.version}) disponible en GitHub.\n"
                    "¿Deseas descargarla e instalarla ahora?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes,
                )
                if ans == QMessageBox.StandardButton.Yes:
                    btn_check.setEnabled(False)
                    app_updater.download_and_install_async(info)
            manual_trigger["active"] = False

        def _on_install_ready(exe_path: str):
            btn_check.setEnabled(True)
            progress_bar.setValue(100)
            try:
                AppUpdaterService.launch_installer(exe_path)
                if hasattr(ventana, "salir_programa"):
                    QTimer.singleShot(400, ventana.salir_programa)
            except Exception as error:
                lbl_status.setText(f"No se pudo iniciar el instalador: {error}")

        def _on_failed(err_msg: str):
            btn_check.setEnabled(True)
            progress_bar.setVisible(False)
            lbl_status.setText(err_msg)
            manual_trigger["active"] = False

        btn_check.clicked.connect(_start_manual_check)
        app_updater.progress_changed.connect(_on_progress)
        app_updater.check_finished.connect(_on_check_finished)
        app_updater.install_ready.connect(_on_install_ready)
        app_updater.update_failed.connect(_on_failed)

        if hasattr(cfg, "add_integration_widget"):
            cfg.add_integration_widget(block)

    def _auto_check():
        if app_updater.auto_update_enabled():
            app_updater.check_now_async(auto_install=False)

    QTimer.singleShot(5000, _auto_check)
    return app_updater


def _setup_youtube_account(ventana, page: PlayerPage) -> None:
    ventana.youtube_auth_service = youtube_auth_service

    def _refresh_downloaders(_connected: bool, _msg: str):
        for attr in ("downloader_sp", "downloader_yt"):
            dl = getattr(ventana, attr, None)
            if dl is not None and hasattr(dl, "refresh_youtube_client"):
                dl.refresh_youtube_client()
        provider_registry.refresh_all_sessions()
        explore_page = getattr(ventana, "explore_page", None)
        if explore_page is not None:
            explore_page.load_home(force_refresh=True)

    youtube_auth_service.session_changed.connect(_refresh_downloaders)

    def _on_expired(message: str):
        QMessageBox.warning(ventana, "Sesión de YouTube caducada", message)

    youtube_auth_service.session_expired.connect(_on_expired)

    cfg = getattr(ventana, "configuracion_page", None)
    if cfg is None:
        return

    block = QFrame(cfg)
    block.setObjectName("songPanel")
    bl = QVBoxLayout(block)
    bl.setContentsMargins(14, 12, 14, 12)
    bl.setSpacing(6)

    lbl_title = QLabel("Cuenta de YouTube", block)
    lbl_title.setStyleSheet("font-size: 11pt; font-weight: bold; background: transparent;")
    bl.addWidget(lbl_title)

    lbl_status = QLabel("", block)
    lbl_status.setStyleSheet("background: transparent;")
    bl.addWidget(lbl_status)

    lbl_privacy = QLabel(
        "El inicio de sesión se realiza mediante la pantalla oficial de permisos de Google "
        "en tu navegador predeterminado. Los tokens se guardan cifrados solo en este equipo.",
        block,
    )
    lbl_privacy.setWordWrap(True)
    lbl_privacy.setStyleSheet(
        f"color: {theme_color('secondary', '#b0a4bd')}; font-size: 8.5pt; background: transparent;"
    )
    bl.addWidget(lbl_privacy)

    btn_row = QHBoxLayout()
    btn_row.setContentsMargins(0, 2, 0, 0)
    btn_row.setSpacing(8)

    btn_login = QPushButton("Iniciar sesión en YouTube", block)
    yt_pm = load_resource_pixmap(
        os.path.join("recursos", "YouTube_Icon", "Digital", "01 Red", "yt_icon_red_digital.png"),
        size=18,
    )
    if not yt_pm.isNull():
        from PySide6.QtGui import QIcon

        btn_login.setIcon(QIcon(yt_pm))
        btn_login.setIconSize(QSize(18, 18))
    btn_login.setCursor(Qt.CursorShape.PointingHandCursor)
    btn_playlists = QPushButton("Importar / exportar mis playlists de YT Music", block)
    btn_playlists.setCursor(Qt.CursorShape.PointingHandCursor)
    btn_logout = QPushButton("Cerrar sesión", block)
    btn_logout.setCursor(Qt.CursorShape.PointingHandCursor)

    btn_row.addWidget(btn_login)
    btn_row.addWidget(btn_playlists)
    btn_row.addWidget(btn_logout)
    btn_row.addStretch(1)
    bl.addLayout(btn_row)

    def _sync_ui(_connected: bool = False, _msg: str = ""):
        connected = youtube_auth_service.is_authenticated()
        expired = youtube_auth_service.is_expired_by_timestamp()
        ok_col = theme_color("success", "#4caf50")
        err_col = theme_color("error", "#e55353")
        sec_col = theme_color("secondary", "#b0a4bd")
        color = err_col if expired else (ok_col if connected else sec_col)
        lbl_status.setText(f"Estado: {youtube_auth_service.status_summary()}")
        lbl_status.setStyleSheet(f"color: {color}; font-weight: 600; background: transparent;")
        btn_playlists.setEnabled(connected)
        btn_logout.setEnabled(connected)
        btn_login.setText("Renovar sesión de YouTube" if connected else "Iniciar sesión en YouTube")

    def _open_login():
        dialog = YouTubeLoginDialog(youtube_auth_service, ventana)
        if dialog.exec() == dialog.DialogCode.Accepted:
            QMessageBox.information(
                ventana,
                "Sesión iniciada",
                "Tu cuenta de YouTube se conectó desde tu navegador predeterminado y "
                "las cookies se guardaron cifradas localmente en este equipo.",
            )

    def _open_playlists():
        dialog = YouTubePlaylistsDialog(youtube_auth_service, ventana)
        dialog.exec()
        page.playlist_service.importar_desde_provisional()

    def _do_logout():
        answer = QMessageBox.question(
            ventana,
            "Cerrar sesión de YouTube",
            "¿Deseas cerrar sesión y borrar las cookies guardadas en este equipo?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            youtube_auth_service.logout()

    btn_login.clicked.connect(_open_login)
    btn_playlists.clicked.connect(_open_playlists)
    btn_logout.clicked.connect(_do_logout)
    youtube_auth_service.session_changed.connect(_sync_ui)
    _sync_ui()

    if hasattr(cfg, "add_integration_widget"):
        cfg.add_integration_widget(block)


def _setup_streaming_settings(ventana, page: PlayerPage) -> None:
    cfg = getattr(ventana, "configuracion_page", None)
    if cfg is None:
        return

    block = QWidget(cfg)
    block.setStyleSheet("background: transparent;")
    bl = QVBoxLayout(block)
    bl.setContentsMargins(0, 8, 0, 8)
    bl.setSpacing(6)

    lbl_title = QLabel("Streaming y caché temporal", block)
    lbl_title.setStyleSheet("font-weight: bold; background: transparent;")
    bl.addWidget(lbl_title)

    # Interruptores de proveedores registrados (YouTube Music + futuros)
    for entry in provider_registry.all_entries():
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        suffix = "" if entry.implemented else " (próximamente)"
        lbl_p = QLabel(f"Proveedor: {entry.provider.display_name}{suffix}", block)
        lbl_p.setStyleSheet("background: transparent;")
        row.addWidget(lbl_p)

        sw = ToggleSwitch(checked=entry.enabled, parent=block)
        sw.setEnabled(entry.implemented)
        sw.toggled.connect(
            lambda checked, pid=entry.provider.provider_id: provider_registry.set_provider_enabled(
                pid, checked
            )
        )
        row.addWidget(sw)
        row.addStretch(1)
        bl.addLayout(row)

    cache_row = QHBoxLayout()
    cache_row.setContentsMargins(0, 4, 0, 0)
    cache_row.setSpacing(10)
    btn_clear_cache = QPushButton("Borrar caché temporal", block)
    btn_clear_cache.setCursor(Qt.CursorShape.PointingHandCursor)
    lbl_cache_status = QLabel("", block)
    lbl_cache_status.setStyleSheet(
        f"color: {theme_color('secondary', '#b0a4bd')}; background: transparent;"
    )
    cache_row.addWidget(btn_clear_cache)
    cache_row.addWidget(lbl_cache_status, 1)
    bl.addLayout(cache_row)

    def _clear_temp_cache():
        stream_resolver.cleanup_temp_files()
        explore_page = getattr(ventana, "explore_page", None)
        if explore_page is not None:
            explore_page.clear_caches()
        page._cover_cache._cache.clear()
        for folder in (covers_dir(), lyrics_cache_dir(), obtener_ruta_cache()):
            if os.path.isdir(folder):
                for fname in os.listdir(folder):
                    fp = os.path.join(folder, fname)
                    try:
                        if os.path.isfile(fp):
                            os.remove(fp)
                        elif os.path.isdir(fp):
                            shutil.rmtree(fp, ignore_errors=True)
                    except OSError:
                        pass
        lbl_cache_status.setText(
            "Caché temporal de portadas, resultados y audio borrada (descargas intactas)."
        )

    btn_clear_cache.clicked.connect(_clear_temp_cache)

    yt_prov = provider_registry.get_provider("ytmusic")
    terms_text = (
        yt_prov.get_terms_notice()
        if yt_prov is not None
        else "El streaming reproduce pistas sin almacenarlas en tu biblioteca ni historial."
    )
    lbl_terms = QLabel(f"Origen y términos: {terms_text}", block)
    lbl_terms.setWordWrap(True)
    lbl_terms.setStyleSheet(
        f"color: {theme_color('secondary', '#b0a4bd')}; font-size: 8.5pt; background: transparent;"
    )
    bl.addWidget(lbl_terms)

    if hasattr(cfg, "add_integration_widget"):
        cfg.add_integration_widget(block)


def _wire_explore_and_download_views(
    ventana,
    page: PlayerPage,
    ctx_menu: ContextMenuService,
) -> None:
    explore_page = getattr(ventana, "explore_page", None)
    if explore_page is not None:
        def _on_explore_play(trk: TrackInfo, track_list: list, idx: int):
            # Reproduce al instante y lanza una radio personalizada para esa canción
            # manteniendo al usuario navegando en Explorar.
            fallback_rest = [t for i, t in enumerate(track_list) if i != idx]
            page.play_streaming_queue([trk] + fallback_rest, start_index=0, autoplay=True)

            video_id = trk.ytmusic_id
            if not video_id:
                return

            import threading

            seed_id = trk.track_id

            def _load_song_radio():
                try:
                    client = youtube_auth_service.create_ytmusic_client()
                    watch = client.get_watch_playlist(videoId=video_id, radio=True, limit=25) or {}
                    raw_tracks = watch.get("tracks") or []
                    radio_tracks = []
                    for item in raw_tracks:
                        vid = str(item.get("videoId") or "").strip()
                        if not vid or vid == video_id:
                            continue
                        artists = item.get("artists") or []
                        art_str = ", ".join(
                            a.get("name", "") if isinstance(a, dict) else str(a)
                            for a in artists
                            if a
                        ) or "Desconocido"
                        alb = item.get("album") or {}
                        alb_name = alb.get("name", "") if isinstance(alb, dict) else ""
                        thumbs = item.get("thumbnail") or item.get("thumbnails") or []
                        cov = thumbs[-1].get("url", "") if thumbs else f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
                        radio_tracks.append(
                            TrackInfo(
                                path=f"https://music.youtube.com/watch?v={vid}",
                                title=str(item.get("title") or "Sin título"),
                                artist=art_str,
                                album=alb_name,
                                duration_s=float(item.get("duration_seconds") or 0),
                                source_type="streaming",
                                ytmusic_id=vid,
                                cover_url=cov,
                            )
                        )
                    if radio_tracks and hasattr(ventana, "_dispatcher"):
                        def _apply_radio():
                            page.set_radio_upcoming_tracks(seed_id, radio_tracks)
                            drawer = getattr(ventana, "right_drawer", None)
                            if drawer is not None:
                                cur = page.current_track()
                                drawer.set_queue_tracks(
                                    page.queue.upcoming(), cur.path if cur else ""
                                )
                        ventana._dispatcher.post(_apply_radio)
                except Exception:
                    pass

            threading.Thread(target=_load_song_radio, name="explore-song-radio", daemon=True).start()

        def _on_explore_more(trk: TrackInfo, global_pos):
            ctx = ctx_menu.build_context(
                track=trk,
                source=MenuSource.EXPLORE,
            )
            ctx_menu.open_menu(ctx, global_pos)

        explore_page.play_streaming_requested.connect(_on_explore_play)
        explore_page.more_options_requested.connect(_on_explore_more)

    web_view = getattr(ventana, "web_search_view", None)
    if web_view is not None:
        web_view.bind_main_player(page)
        ventana.page_stack.currentChanged.connect(
            lambda _idx: web_view.stop_preview()
            if ventana.page_stack.currentWidget() is not getattr(ventana, "download_page", None)
            else None
        )

        def _on_web_more(item: dict, global_pos):
            vid = str(item.get("ytmusic_id") or "")
            track = TrackInfo(
                path=str(item.get("url") or f"https://music.youtube.com/watch?v={vid}"),
                title=str(item.get("name") or "Sin título"),
                artist=str(item.get("artist") or "Desconocido"),
                album=str(item.get("album") or "YouTube Music"),
                duration_s=float(item.get("duration_ms") or 0) / 1000.0,
                source_type="streaming",
                ytmusic_id=vid,
                cover_url=str(item.get("cover_url") or ""),
            )
            ctx = ctx_menu.build_context(
                track=track,
                source=MenuSource.WEB_SEARCH,
                raw_item=item,
            )
            ctx_menu.open_menu(ctx, global_pos)

        web_view.more_options_requested.connect(_on_web_more)

    hist_view = getattr(ventana, "download_history_view", None)
    if hist_view is not None:
        def _play_local_file(file_path: str):
            if not os.path.isfile(file_path):
                return
            trk = read_track(file_path)
            page.queue.set_items([trk], start=0)
            page._play_current(autoplay=True)
            ventana._select_page(ventana.page_stack.indexOf(page))

        hist_view.play_file_requested.connect(_play_local_file)

        def _on_history_more(entry, global_pos):
            has_file = bool(entry.file_path and os.path.isfile(entry.file_path))
            if has_file:
                track = read_track(entry.file_path)
                if entry.ytmusic_id and not track.ytmusic_id:
                    track.ytmusic_id = entry.ytmusic_id
            else:
                track = TrackInfo(
                    path=entry.file_path or entry.source_url,
                    title=entry.title,
                    artist=entry.artist,
                    source_type="streaming" if entry.ytmusic_id else "local",
                    ytmusic_id=entry.ytmusic_id,
                    cover_url=entry.cover_url,
                )
            ctx = ctx_menu.build_context(
                track=track,
                source=MenuSource.DOWNLOAD_HISTORY,
                history_entry=entry,
            )
            ctx_menu.open_menu(ctx, global_pos)

        hist_view.more_options_requested.connect(_on_history_more)


def integrar_reproductor(ventana):
    """Devuelve la PlayerPage, o None si la ventana usa un layout sin sidebar."""
    try:
        stack = getattr(ventana, "page_stack", None)
        sidebar = ventana.findChild(QFrame, "sidebar")
        if stack is None or sidebar is None:
            return None

        page = PlayerPage()
        ctx_menu = ContextMenuService(ventana, page)
        ventana.context_menu_service = ctx_menu
        page.set_context_menu_service(ctx_menu)

        player_nav_btn, _explore_page = _rewire_sidebar_and_explore(ventana, page)
        mini_bar = _setup_persistent_mini_player(ventana, page)
        _setup_live_theme_updates(ventana, page, player_nav_btn, mini_bar)
        _setup_tray_and_notifications(ventana, page)
        _wire_explore_and_download_views(ventana, page, ctx_menu)

        bridge = WindowsMediaBridge(
            ventana,
            on_play_pause=page.toggle_play,
            on_prev=page.prev_track,
            on_next=page.next_track,
            on_stop=page.engine.stop,
            on_play=page.engine.play,
            on_pause=page.engine.pause,
        )
        page.playing_changed.connect(bridge.set_playing)
        for delay in (500, 2000, 4500):
            QTimer.singleShot(delay, bridge.ensure_taskbar_buttons)

        if hasattr(ventana, "mostrar_ventana"):
            orig_mostrar = ventana.mostrar_ventana

            def _mostrar_con_tb():
                orig_mostrar()
                QTimer.singleShot(200, bridge.ensure_taskbar_buttons)

            ventana.mostrar_ventana = _mostrar_con_tb

        ventana.player_page = page
        ventana._windows_media_bridge = bridge
        discord = _setup_discord(ventana, page)
        _setup_windows_startup(ventana, page)
        _setup_app_updater(ventana)
        _setup_ytdlp_updater(ventana, page)
        _setup_youtube_account(ventana, page)
        _setup_streaming_settings(ventana, page)

        sidebar = ventana.findChild(QFrame, "sidebar")

        def _apply_sidebar_tint(color):
            if sidebar is None:
                return
            if color is None or getattr(ventana, "page_stack", None) is None or ventana.page_stack.currentWidget() is not page:
                sidebar.setStyleSheet("")
                return
            top_c = color.darker(115).name()
            bot_c = color.darker(160).name()
            sidebar.setStyleSheet(
                "QFrame#sidebar {"
                f"background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 {top_c}, stop:1 {bot_c});"
                "border-right: 1px solid rgba(255,255,255,0.12);"
                "}"
            )

        page.sidebar_tint_changed.connect(_apply_sidebar_tint)
        ventana.page_stack.currentChanged.connect(
            lambda _idx: _apply_sidebar_tint(
                page._dominant_color if (ventana.page_stack.currentWidget() is page and page._main_stack.currentIndex() == 1) else None
            )
        )

        def _cleanup():
            web_view = getattr(ventana, "web_search_view", None)
            if web_view is not None:
                web_view.stop_preview()
            stream_resolver.cleanup_temp_files()
            discord.shutdown()
            bridge.shutdown()
            page.shutdown()

        ventana.destroyed.connect(_cleanup)
        return page
    except Exception:
        log.exception("No se pudo integrar el reproductor")
        return None