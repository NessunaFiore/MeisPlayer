"""Ventana flotante animada/reposicionable y ContextMenuService universal."""

from typing import Callable, List, Optional

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPoint,
    QPropertyAnimation,
    QRect,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QFont, QKeyEvent
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from meisplayer.ui.context_menu.actions import create_default_actions
from meisplayer.ui.context_menu.models import (
    GROUP_ORDER,
    MenuAction,
    MenuContext,
    MenuSubItem,
)
from meisplayer.ui.icons import make_player_icon, theme_color
from meisplayer.ui.toast import ToastManager


class _MenuRowButton(QPushButton):
    """Fila clicable y navegable por teclado dentro del menú flotante."""

    hovered = Signal(int)

    def __init__(
        self,
        row_index: int,
        icon_text: str,
        label: str,
        has_submenu: bool = False,
        enabled: bool = True,
        tooltip: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.row_index = row_index
        self.has_submenu = has_submenu
        self.setObjectName("ctxMenuRow")
        self.setEnabled(enabled)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(
            Qt.CursorShape.PointingHandCursor
            if enabled
            else Qt.CursorShape.ArrowCursor
        )
        if tooltip:
            self.setToolTip(tooltip)
        self.setFixedHeight(32)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 10, 0)
        layout.setSpacing(8)

        lbl_icon = QLabel(self)
        lbl_icon.setFixedSize(18, 18)
        lbl_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lbl_icon.setStyleSheet("background: transparent; border: none;")
        if icon_text:
            icon_col = (
                theme_color("accent", "#e879b9")
                if icon_text == "heart_filled"
                else (
                    theme_color("foreground", "#ffffff")
                    if enabled
                    else theme_color("secondary", "#b0a4bd")
                )
            )
            lbl_icon.setPixmap(make_player_icon(icon_text, icon_col, 15).pixmap(15, 15))

        lbl_text = QLabel(label, self)
        lbl_text.setFont(QFont("Segoe UI", 9))
        lbl_text.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lbl_text.setStyleSheet("background: transparent; border: none;")

        layout.addWidget(lbl_icon)
        layout.addWidget(lbl_text, 1)

        if has_submenu:
            lbl_arrow = QLabel(self)
            lbl_arrow.setFixedSize(14, 14)
            lbl_arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_arrow.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            lbl_arrow.setStyleSheet("background: transparent; border: none;")
            lbl_arrow.setPixmap(
                make_player_icon(
                    "chevron_right", theme_color("secondary", "#b0a4bd"), 12
                ).pixmap(12, 12)
            )
            layout.addWidget(lbl_arrow)

    def enterEvent(self, event) -> None:
        if self.isEnabled():
            self.hovered.emit(self.row_index)
        super().enterEvent(event)


class FloatingContextMenu(QFrame):
    """
    Menú flotante reutilizable:
    - Se abre en la posición exacta del cursor o anclado a un botón '...'.
    - Se reposiciona automáticamente para no salirse nunca de la ventana/pantalla.
    - Soporta submenús laterales reposicionables.
    - Navegable con teclado (flechas, Enter, Esc) y se cierra al hacer clic fuera o scroll.
    - Animación suave de aparición y colores por variables de tema.
    """

    closed = Signal()

    def __init__(
        self,
        entries: List[dict],
        anchor_window: Optional[QWidget] = None,
        parent_menu: Optional["FloatingContextMenu"] = None,
    ) -> None:
        flags = (
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        super().__init__(parent_menu, flags)
        if parent_menu is not None:
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setObjectName("floatingContextMenu")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._anchor_window = anchor_window
        self._parent_menu = parent_menu
        self._entries = entries
        self._buttons: List[_MenuRowButton] = []
        self._callbacks: List[Optional[Callable[[], None]]] = []
        self._submenus_data: List[Optional[List[MenuSubItem]]] = []
        self._active_row: int = -1
        self._open_submenu: Optional[FloatingContextMenu] = None
        self._submenu_owner_row: int = -1

        self._anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._anim.setDuration(115)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._build_ui()
        self._apply_theme()

        # Solo el menú raíz instala el filtro global para cerrar al hacer clic fuera o scroll.
        if self._parent_menu is None:
            app = QApplication.instance()
            if app is not None:
                app.installEventFilter(self)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(2)

        for entry in self._entries:
            if entry.get("separator"):
                sep = QFrame(self)
                sep.setFrameShape(QFrame.Shape.HLine)
                sep.setObjectName("ctxMenuSeparator")
                sep.setFixedHeight(1)
                layout.addWidget(sep)
                continue

            row_idx = len(self._buttons)
            submenu = entry.get("submenu")
            btn = _MenuRowButton(
                row_index=row_idx,
                icon_text=entry.get("icon", ""),
                label=entry.get("label", ""),
                has_submenu=submenu is not None,
                enabled=bool(entry.get("enabled", True)),
                tooltip=entry.get("tooltip", ""),
                parent=self,
            )
            btn.hovered.connect(self._on_row_hovered)
            btn.clicked.connect(lambda _=False, idx=row_idx: self._trigger_row(idx))
            layout.addWidget(btn)
            self._buttons.append(btn)
            self._callbacks.append(entry.get("callback"))
            self._submenus_data.append(submenu)

        self.setMinimumWidth(225)
        self.adjustSize()

    def _apply_theme(self) -> None:
        surface = theme_color("surface", theme_color("background", "#201729"))
        border = theme_color("outline", "#453654")
        fg = theme_color("foreground", "#ffffff")
        secondary = theme_color("secondary", "#9f92ad")
        hover = theme_color("hover", "#322440")
        accent = theme_color("accent", "#e879b9")

        self.setStyleSheet(
            f"QFrame#floatingContextMenu {{"
            f"  background-color: {surface};"
            f"  border: 1px solid {border};"
            f"  border-radius: 10px;"
            f"}}"
            f"QFrame#ctxMenuSeparator {{"
            f"  background-color: {border};"
            f"  border: none;"
            f"  margin: 4px 6px;"
            f"}}"
            f"QPushButton#ctxMenuRow {{"
            f"  background: transparent;"
            f"  color: {fg};"
            f"  border: none;"
            f"  border-radius: 6px;"
            f"  text-align: left;"
            f"}}"
            f"QPushButton#ctxMenuRow[highlighted='true'] {{"
            f"  background-color: {hover};"
            f"  border-left: 2px solid {accent};"
            f"}}"
            f"QPushButton#ctxMenuRow:disabled {{"
            f"  color: {secondary};"
            f"}}"
        )

    def _bounds_rect(self, target_pos: QPoint) -> QRect:
        screen = QApplication.screenAt(target_pos) or QApplication.primaryScreen()
        screen_rect = screen.availableGeometry() if screen is not None else QRect(0, 0, 1920, 1080)
        if self._anchor_window is not None and self._anchor_window.isVisible():
            win_rect = self._anchor_window.frameGeometry()
            inter = win_rect.intersected(screen_rect)
            if inter.width() >= self.width() + 12 and inter.height() >= self.height() + 12:
                return inter
        return screen_rect

    def show_at(self, global_pos: QPoint) -> None:
        self.adjustSize()
        bounds = self._bounds_rect(global_pos)
        w, h = self.width(), self.height()
        margin = 6

        x = global_pos.x()
        y = global_pos.y()
        if x + w > bounds.right() - margin:
            x = global_pos.x() - w
        if y + h > bounds.bottom() - margin:
            y = global_pos.y() - h

        x = max(bounds.left() + margin, min(x, bounds.right() - w - margin))
        y = max(bounds.top() + margin, min(y, bounds.bottom() - h - margin))

        self.move(x, y)
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        if self._parent_menu is None:
            self.activateWindow()
            self.setFocus(Qt.FocusReason.PopupFocusReason)

        self._anim.stop()
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()

    def _set_highlighted(self, row_idx: int) -> None:
        if row_idx == self._active_row:
            return
        if 0 <= self._active_row < len(self._buttons):
            old = self._buttons[self._active_row]
            old.setProperty("highlighted", False)
            old.style().unpolish(old)
            old.style().polish(old)
        self._active_row = row_idx
        if 0 <= row_idx < len(self._buttons):
            cur = self._buttons[row_idx]
            cur.setProperty("highlighted", True)
            cur.style().unpolish(cur)
            cur.style().polish(cur)

    def _on_row_hovered(self, row_idx: int) -> None:
        self._set_highlighted(row_idx)
        sub_items = self._submenus_data[row_idx]
        if sub_items is not None:
            if self._submenu_owner_row != row_idx:
                self._open_submenu_for(row_idx)
        else:
            self._close_submenu()

    def _open_submenu_for(self, row_idx: int) -> None:
        self._close_submenu()
        sub_items = self._submenus_data[row_idx]
        if not sub_items:
            return

        entries = []
        for item in sub_items:
            if item.is_separator:
                entries.append({"separator": True})
            else:
                def _wrapped(cb=item.callback):
                    self._close_all()
                    if callable(cb):
                        QTimer.singleShot(0, cb)

                entries.append(
                    {
                        "label": item.label,
                        "icon": item.icon_name,
                        "enabled": item.enabled,
                        "callback": _wrapped,
                    }
                )

        sub = FloatingContextMenu(
            entries,
            anchor_window=self._anchor_window,
            parent_menu=self,
        )
        btn = self._buttons[row_idx]
        right_edge = btn.mapToGlobal(QPoint(btn.width(), 0))
        left_edge = btn.mapToGlobal(QPoint(0, 0))
        bounds = sub._bounds_rect(right_edge)

        sub.adjustSize()
        if right_edge.x() + sub.width() <= bounds.right() - 6:
            target = QPoint(right_edge.x() + 2, right_edge.y() - 6)
        else:
            target = QPoint(left_edge.x() - sub.width() - 2, left_edge.y() - 6)

        self._open_submenu = sub
        self._submenu_owner_row = row_idx
        sub.show_at(target)

    def _close_submenu(self) -> None:
        if self._open_submenu is not None:
            sub = self._open_submenu
            self._open_submenu = None
            self._submenu_owner_row = -1
            sub.close()

    def _close_all(self) -> None:
        self._close_submenu()
        parent = self._parent_menu
        self.close()
        if parent is not None:
            parent._close_all()

    def _trigger_row(self, row_idx: int) -> None:
        if not (0 <= row_idx < len(self._buttons)):
            return
        if not self._buttons[row_idx].isEnabled():
            return
        if self._submenus_data[row_idx] is not None:
            self._open_submenu_for(row_idx)
            return
        cb = self._callbacks[row_idx]
        self._close_all()
        if callable(cb):
            QTimer.singleShot(0, cb)

    def _move_selection(self, delta: int) -> None:
        enabled = [i for i, b in enumerate(self._buttons) if b.isEnabled()]
        if not enabled:
            return
        if self._active_row not in enabled:
            self._set_highlighted(enabled[0] if delta > 0 else enabled[-1])
            return
        pos = enabled.index(self._active_row)
        next_pos = (pos + delta) % len(enabled)
        self._set_highlighted(enabled[next_pos])

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self._close_all()
            event.accept()
            return
        if key == Qt.Key.Key_Down:
            self._move_selection(1)
            event.accept()
            return
        if key == Qt.Key.Key_Up:
            self._move_selection(-1)
            event.accept()
            return
        if key == Qt.Key.Key_Right and 0 <= self._active_row < len(self._buttons):
            if self._submenus_data[self._active_row] is not None:
                self._open_submenu_for(self._active_row)
                event.accept()
                return
        if key == Qt.Key.Key_Left and self._parent_menu is not None:
            parent = self._parent_menu
            self.close()
            parent.setFocus(Qt.FocusReason.PopupFocusReason)
            event.accept()
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if 0 <= self._active_row < len(self._buttons):
                self._trigger_row(self._active_row)
            event.accept()
            return
        super().keyPressEvent(event)

    def _contains_global_pos(self, gpos: QPoint) -> bool:
        if self.isVisible() and self.frameGeometry().contains(gpos):
            return True
        if self._open_submenu is not None and self._open_submenu._contains_global_pos(gpos):
            return True
        return False

    def eventFilter(self, watched, event) -> bool:
        if not self.isVisible():
            return super().eventFilter(watched, event)
        etype = event.type()
        if etype == QEvent.Type.Wheel:
            self._close_all()
        elif etype == QEvent.Type.MouseButtonPress:
            gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else None
            if gpos is not None and not self._contains_global_pos(gpos):
                self._close_all()
        elif etype == QEvent.Type.ApplicationDeactivate:
            self._close_all()
        return super().eventFilter(watched, event)

    def closeEvent(self, event) -> None:
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        self._close_submenu()
        self.closed.emit()
        super().closeEvent(event)


class ContextMenuService:
    """
    Servicio central POO para abrir el menú contextual universal desde cualquier
    vista (clic derecho o botón '...') usando un único registro de acciones.
    """

    def __init__(
        self,
        main_window: QWidget,
        player_page,
        actions: Optional[List[MenuAction]] = None,
    ) -> None:
        self._main_window = main_window
        self._player_page = player_page
        self._toast = ToastManager(main_window)
        self._actions: List[MenuAction] = (
            list(actions) if actions is not None else create_default_actions()
        )
        self._active_menu: Optional[FloatingContextMenu] = None

    def register_action(self, action: MenuAction) -> None:
        """Permite registrar nuevas opciones en el futuro sin tocar el servicio."""
        self._actions.append(action)

    def show_toast(self, message: str) -> None:
        self._toast.show(message)

    def build_context(
        self,
        track,
        source,
        playlist_id: Optional[str] = None,
        queue_index: Optional[int] = None,
        row_tracks=None,
        row_index: int = -1,
        history_entry=None,
        raw_item: Optional[dict] = None,
    ) -> MenuContext:
        return MenuContext(
            track=track,
            source=source,
            main_window=self._main_window,
            player_page=self._player_page,
            playlist_service=getattr(self._player_page, "playlist_service", None),
            favorites_service=getattr(self._player_page, "favorites_service", None),
            toast=self.show_toast,
            playlist_id=playlist_id,
            queue_index=queue_index,
            row_tracks=list(row_tracks) if row_tracks else [],
            row_index=row_index,
            history_entry=history_entry,
            raw_item=raw_item,
        )

    def open_menu(
        self,
        ctx: MenuContext,
        global_pos: QPoint,
        anchor_window: Optional[QWidget] = None,
    ) -> None:
        """Construye y muestra el menú flotante exactamente en global_pos."""
        if self._active_menu is not None:
            self._active_menu.close()
            self._active_menu = None

        entries = self._build_entries(ctx)
        if not entries:
            return

        menu = FloatingContextMenu(
            entries,
            anchor_window=anchor_window or self._main_window,
        )
        self._active_menu = menu
        menu.show_at(global_pos)

    def _build_entries(self, ctx: MenuContext) -> List[dict]:
        entries: List[dict] = []
        for group in GROUP_ORDER:
            group_actions = [
                a for a in self._actions if a.group == group and a.is_visible(ctx)
            ]
            group_actions.sort(key=lambda a: a.order)
            if not group_actions:
                continue

            if entries:
                entries.append({"separator": True})

            for action in group_actions:
                sub = action.get_submenu(ctx)
                enabled = action.is_enabled(ctx)
                entries.append(
                    {
                        "label": action.get_label(ctx),
                        "icon": action.get_icon(ctx),
                        "enabled": enabled,
                        "tooltip": action.get_tooltip(ctx),
                        "submenu": sub,
                        "callback": (
                            (lambda act=action: act.execute(ctx))
                            if (enabled and sub is None)
                            else None
                        ),
                    }
                )
        return entries