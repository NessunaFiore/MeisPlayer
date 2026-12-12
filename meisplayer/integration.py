"""Integra el reproductor en la ventana existente SIN modificar VentanaPrincipal
ni interfaz_principal: añade una página al QStackedWidget y un botón al sidebar."""

import logging

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QFrame, QToolButton

from meisplayer.ui.player_page import PlayerPage
from meisplayer.ui.strings import t

log = logging.getLogger("meisplayer")


def _play_icon(color: str) -> QIcon:
    pm = QPixmap(24, 24)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(color), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(3, 3, 18, 18)
    p.setBrush(QColor(color))
    p.drawPolygon(QPolygonF([QPointF(10, 8), QPointF(10, 16), QPointF(16, 12)]))
    p.end()
    return QIcon(pm)


def integrar_reproductor(ventana):
    """Devuelve la PlayerPage, o None si la ventana usa un layout sin sidebar (tema vinyl)."""
    try:
        stack = getattr(ventana, "page_stack", None)
        sidebar = ventana.findChild(QFrame, "sidebar")
        if stack is None or sidebar is None:
            return None

        page = PlayerPage()
        index = stack.addWidget(page)

        try:
            from ui.styles import THEME_DARK

            color = THEME_DARK["icon"]
        except Exception:
            color = "#e6e6e6"

        button = QToolButton()
        button.setText(t("nav"))
        button.setIcon(_play_icon(color))
        button.setIconSize(QSize(22, 22))
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        button.setObjectName("navButton")
        button.setFixedSize(100, 70)  # = NAV_BUTTON_SIZE de la UI existente
        button.setCheckable(True)
        button.clicked.connect(lambda _=False, i=index: ventana._select_page(i))
        ventana.nav_group.addButton(button, index)
        ventana.nav_buttons.append(button)  # índice == posición en page_stack

        layout = sidebar.layout()
        # insertar antes del stretch (justo después del último botón de navegación)
        pos = layout.indexOf(ventana.nav_buttons[index - 1]) + 1
        layout.insertWidget(pos, button, alignment=Qt.AlignmentFlag.AlignHCenter)

        ventana.player_page = page
        ventana.destroyed.connect(page.shutdown)
        return page
    except Exception:
        log.exception("No se pudo integrar el reproductor")
        return None
