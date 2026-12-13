#historial.py
import json
import os
from datetime import datetime

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from Conf_idioma.idioma_manager import tr
from ui.styles import THEME_DARK, cargar_pixmap, descargar_caratula

MAX_HISTORIAL = 50
COVER_SIZE = 56


class HistorialStore:
    """Guarda el historial en un JSON junto a ultima_busqueda.json."""

    def __init__(self, ruta):
        self.ruta = ruta
        self.items = []
        self.cargar()

    def cargar(self):
        self.items = []
        if not os.path.exists(self.ruta):
            return
        try:
            with open(self.ruta, "r", encoding="utf-8") as archivo:
                datos = json.load(archivo)
            if isinstance(datos, list):
                self.items = [
                    item for item in datos
                    if isinstance(item, dict) and item.get("url")
                ]
        except (OSError, ValueError) as error:
            print(f"No se pudo leer el historial: {error}")

    def guardar(self):
        try:
            with open(self.ruta, "w", encoding="utf-8") as archivo:
                json.dump(self.items, archivo, ensure_ascii=False, indent=4)
        except OSError as error:
            print(f"No se pudo guardar el historial: {error}")

    def agregar(self, item):
        item["fecha"] = datetime.now().isoformat(timespec="minutes")
        self.items = [i for i in self.items if i["url"] != item["url"]]
        self.items.insert(0, item)
        self.items = self.items[:MAX_HISTORIAL]
        self.guardar()

    def eliminar(self, url):
        self.items = [i for i in self.items if i["url"] != url]
        self.guardar()

    def vaciar(self):
        self.items = []
        self.guardar()


class HistorialCard(QFrame):
    abrir = Signal(str)
    eliminar = Signal(str)

    def __init__(self, item, parent=None):
        super().__init__(parent)
        self.item = item
        self.setObjectName("historialCard")
        self.setStyleSheet(
            f"#historialCard {{ background: {THEME_DARK['background']};"
            f" border: 1px solid {THEME_DARK['outline']}; border-radius: 8px; }}"
            f"#historialCard:hover {{ background: {THEME_DARK['hover']}; }}"
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(12)

        self.cover = QLabel()
        self.cover.setFixedSize(COVER_SIZE, COVER_SIZE)
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover.setStyleSheet(
            f"background: {THEME_DARK['field']}; border-radius: 6px;"
        )
        layout.addWidget(self.cover)

        textos = QVBoxLayout()
        textos.setSpacing(2)
        nombre = QLabel(item.get("nombre", ""))
        nombre.setStyleSheet(
            f"color: {THEME_DARK['foreground']}; font-weight: 700;"
            " font-size: 10pt; background: transparent; border: none;"
        )
        detalle = QLabel(self._detalle(item))
        detalle.setStyleSheet(
            f"color: {THEME_DARK['secondary']}; font-size: 8pt;"
            " background: transparent; border: none;"
        )
        textos.addStretch()
        textos.addWidget(nombre)
        textos.addWidget(detalle)
        textos.addStretch()
        layout.addLayout(textos, 1)

        btn_abrir = QPushButton(tr("historial_abrir"))
        btn_abrir.setStyleSheet(
            f"QPushButton {{ background-color: {THEME_DARK['button']};"
            f" color: {THEME_DARK['foreground']};"
            f" border: 1.5px solid {THEME_DARK['accent']};"
            " border-radius: 6px; padding: 5px 14px; font-weight: 700; }}"
            f"QPushButton:hover {{ background-color: {THEME_DARK['accent']};"
            f" color: {THEME_DARK['accent_foreground']}; }}"
        )
        btn_abrir.clicked.connect(lambda: self.abrir.emit(self.item["url"]))
        layout.addWidget(btn_abrir)

        btn_borrar = QPushButton("✕")
        btn_borrar.setFlat(True)
        btn_borrar.setFixedWidth(34)
        btn_borrar.setToolTip(tr("historial_eliminar_tooltip"))
        btn_borrar.clicked.connect(lambda: self.eliminar.emit(self.item["url"]))
        layout.addWidget(btn_borrar)

    @staticmethod
    def _detalle(item):
        partes = [tr(f"historial_tipo_{item.get('tipo', 'playlist')}")]
        total = item.get("n_canciones") or 0
        if total:
            clave = "lbl_lista_count_uno" if total == 1 else "lbl_lista_count_varias"
            partes.append(tr(clave, n=total))
        try:
            fecha = datetime.fromisoformat(item.get("fecha", ""))
            partes.append(fecha.strftime("%d/%m/%Y %H:%M"))
        except ValueError:
            pass
        return "  ·  ".join(partes)

    def set_cover(self, pixmap):
        self.cover.setPixmap(pixmap)


class HistorialPage(QWidget):
    abrir_solicitado = Signal(str)
    eliminar_solicitado = Signal(str)
    vaciar_solicitado = Signal()
    _cover_lista = Signal(str, str)  # (url de portada, ruta en caché)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmaps = {}
        self._cover_lista.connect(self._aplicar_cover)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(12)

        header = QHBoxLayout()
        titulo = QLabel(tr("historial_titulo"))
        titulo.setStyleSheet("font-weight: 700; font-size: 18pt;")
        header.addWidget(titulo)
        header.addStretch()
        self.btn_vaciar = QPushButton(tr("historial_borrar_todo"))
        self.btn_vaciar.clicked.connect(self.vaciar_solicitado.emit)
        header.addWidget(self.btn_vaciar)
        root.addLayout(header)

        panel = QFrame()
        panel.setObjectName("songPanel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(8, 8, 8, 8)

        self.lbl_vacio = QLabel(tr("historial_vacio"))
        self.lbl_vacio.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_vacio.setStyleSheet(f"color: {THEME_DARK['secondary']};")
        panel_layout.addWidget(self.lbl_vacio)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        contenedor = QWidget()
        contenedor.setStyleSheet("background: transparent;")
        self.lista_layout = QVBoxLayout(contenedor)
        self.lista_layout.setContentsMargins(0, 0, 4, 0)
        self.lista_layout.setSpacing(6)
        self.scroll.setWidget(contenedor)
        panel_layout.addWidget(self.scroll, 1)
        root.addWidget(panel, 1)

        self.set_items([])

    def set_items(self, items):
        while self.lista_layout.count():
            widget = self.lista_layout.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()

        for item in items:
            card = HistorialCard(item)
            card.abrir.connect(self.abrir_solicitado)
            card.eliminar.connect(self.eliminar_solicitado)
            self.lista_layout.addWidget(card)

            portada = item.get("portada")
            if not portada:
                continue
            if portada in self._pixmaps:
                card.set_cover(self._pixmaps[portada])
            else:
                descargar_caratula(
                    portada,
                    lambda path, url=portada: self._cover_lista.emit(url, path or ""),
                )
        self.lista_layout.addStretch(1)

        hay_items = bool(items)
        self.lbl_vacio.setVisible(not hay_items)
        self.scroll.setVisible(hay_items)
        self.btn_vaciar.setEnabled(hay_items)

    def _aplicar_cover(self, url, path):
        if not path:
            return
        pixmap = cargar_pixmap(path, QSize(COVER_SIZE, COVER_SIZE))
        if pixmap.isNull():
            return
        self._pixmaps[url] = pixmap
        for i in range(self.lista_layout.count()):
            widget = self.lista_layout.itemAt(i).widget()
            if isinstance(widget, HistorialCard) and widget.item.get("portada") == url:
                widget.set_cover(pixmap)