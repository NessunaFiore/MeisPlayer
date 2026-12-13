"""Integra el reproductor en la ventana existente SIN modificar VentanaPrincipal
ni interfaz_principal:
- Inserta Reproductor en 2ª posición del sidebar (encima de Historial).
- Reemplaza el menú de bandeja por Abrir, Anterior, Play/Pausa, Siguiente, Salir.
- Muestra portada y 'Actualmente estás escuchando X' al cerrar a la bandeja.
- Conecta botones de vista previa de barra de tareas y teclas de audífonos."""

import logging
import os

from PySide6.QtCore import QRectF, QSize, QTimer, Qt
from PySide6.QtGui import QAction, QColor, QPainter, QPixmap
from PySide6.QtWidgets import QAbstractButton, QFrame, QHBoxLayout, QLabel, QMenu, QToolButton, QVBoxLayout, QWidget

from meisplayer.integrations import DiscordPresenceService
from meisplayer.ui.icons import make_player_icon, theme_color
from meisplayer.ui.player_page import PlayerPage
from meisplayer.ui.strings import t
from meisplayer.windows_media import WindowsMediaBridge

log = logging.getLogger("meisplayer")


def _rewire_sidebar(ventana, page: PlayerPage) -> None:
    stack = ventana.page_stack
    sidebar = ventana.findChild(QFrame, "sidebar")
    layout = sidebar.layout()

    stack.insertWidget(1, page)

    button = QToolButton()
    button.setText(t("nav"))
    button.setIcon(make_player_icon("nav", theme_color("icon", "#e6e6e6"), 22))
    button.setIconSize(QSize(22, 22))
    button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
    button.setObjectName("navButton")
    button.setFixedSize(100, 70)
    button.setCheckable(True)

    ventana.nav_buttons.insert(1, button)
    layout.insertWidget(1, button, alignment=Qt.AlignmentFlag.AlignHCenter)

    # Re-asignar IDs y clics de todos los botones según su nuevo índice
    for i, btn in enumerate(ventana.nav_buttons):
        if btn.receivers("2clicked()") > 0:
            btn.clicked.disconnect()
        ventana.nav_group.setId(btn, i)
        btn.clicked.connect(lambda _=False, b=btn: ventana._select_page(ventana.nav_buttons.index(b)))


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

    # Notificación al cerrar con la X si se está reproduciendo algo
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


class _ToggleSwitch(QAbstractButton):
    """Interruptor tipo slider (on/off) para Ajustes."""

    def __init__(self, checked: bool = True, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(44, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on = self.isChecked()
        track_col = QColor(theme_color("accent", "#e879b9")) if on else QColor(theme_color("outline", "#5a4b68"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track_col)
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 12, 12)
        thumb_x = self.width() - 21 if on else 3
        p.setBrush(QColor(theme_color("accent_foreground", "#ffffff") if on else "#e6e6e6"))
        p.drawEllipse(QRectF(thumb_x, 3, 18, 18))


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
    if cfg is not None and cfg.layout() is not None:
        lay = cfg.layout()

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

        switch = _ToggleSwitch(checked=discord.enabled, parent=head)
        switch.toggled.connect(discord.set_enabled)
        row.addWidget(switch)
        row.addStretch(1)
        hl.addLayout(row)

        combo = getattr(cfg, "language_combo", None)
        idx = lay.indexOf(combo) - 1 if combo is not None else 2
        lay.insertWidget(max(0, idx), head)

    ventana._discord_service = discord
    return discord


def integrar_reproductor(ventana):
    """Devuelve la PlayerPage, o None si la ventana usa un layout sin sidebar."""
    try:
        stack = getattr(ventana, "page_stack", None)
        sidebar = ventana.findChild(QFrame, "sidebar")
        if stack is None or sidebar is None:
            return None

        page = PlayerPage()
        _rewire_sidebar(ventana, page)
        _setup_tray_and_notifications(ventana, page)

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
            discord.shutdown()
            bridge.shutdown()
            page.shutdown()

        ventana.destroyed.connect(_cleanup)
        return page
    except Exception:
        log.exception("No se pudo integrar el reproductor")
        return None
