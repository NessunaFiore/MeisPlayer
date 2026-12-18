"""Orquestador principal del ciclo de vida de Mei's Player (Hito 1)."""

import logging
import sys
from typing import Optional

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from Conf_idioma.idioma_manager import idioma_esta_configurado, tr
from meisplayer.app.single_instance import SingleInstanceGuard
from meisplayer.core.startup_config import StartupConfigManager
from ui.styles import apply_dark_theme, instalar_filtro_barra_titulo
from ui.theme_manager import theme_manager

log = logging.getLogger("meisplayer")


class MeisPlayerApplication:
    """Encapsula el arranque rápido, instancia única, idioma, config y ventana principal."""

    def __init__(self, argv: Optional[list[str]] = None) -> None:
        self._argv = list(sys.argv if argv is None else argv)
        self._app: Optional[QApplication] = None
        self._guard: Optional[SingleInstanceGuard] = None
        self._main_window = None

    def run(self) -> int:
        app = QApplication.instance() or QApplication(self._argv)
        app.setApplicationName("Mei's Player")
        app.setQuitOnLastWindowClosed(False)
        self._app = app

        applying_changes = "--aplicar-cambios" in self._argv[1:]

        guard = SingleInstanceGuard(parent=app)
        if not guard.acquire(wait_for_restart=applying_changes):
            return 0
        self._guard = guard
        app._mei_single_instance_guard = guard
        app.aboutToQuit.connect(guard.release)

        if not self._init_theme(app):
            guard.release()
            return 1

        if not idioma_esta_configurado():
            if not self._open_language_picker(app):
                guard.release()
                return 0

        if not self._ensure_startup_config():
            guard.release()
            return 1

        self.open_main_window()
        return app.exec()

    def open_main_window(self):
        from VentanaPrincipal import MusicApp

        app = self._app or QApplication.instance()
        ventana = MusicApp()
        if self._guard is not None:
            ventana.set_single_instance_guard(self._guard)
            self._guard.second_instance_detected.connect(ventana.enfocar_instancia_existente)

        self._attach_player_module(ventana)
        self._main_window = ventana
        if app is not None:
            app._mei_main_window = ventana

        ventana.preparar_y_mostrar_centrada(
            on_visible=lambda: QTimer.singleShot(0, ventana.cargar_ultima_busqueda_async)
        )
        return ventana

    @staticmethod
    def _init_theme(app: QApplication) -> bool:
        try:
            selected_theme = theme_manager.load_selected_theme()
            apply_dark_theme(app, selected_theme.theme_id)
            instalar_filtro_barra_titulo(app)
            return True
        except (OSError, ValueError) as error:
            QMessageBox.critical(
                None,
                tr("msg_error_tema_titulo"),
                tr("msg_error_tema", error=error),
            )
            return False

    @staticmethod
    def _open_language_picker(app: QApplication) -> bool:
        from Conf_idioma.seleccion_idioma import SeleccionIdioma

        result = {"continue": False}

        def _on_pick(_code: str) -> None:
            result["continue"] = True

        dialog = SeleccionIdioma(on_seleccion_callback=_on_pick)
        app._mei_idioma_window = dialog
        dialog.exec()
        return result["continue"]

    @staticmethod
    def _ensure_startup_config() -> bool:
        config_manager = StartupConfigManager()
        try:
            config_manager.ensure_ready_config()
            return True
        except (OSError, ValueError) as error:
            QMessageBox.critical(
                None,
                tr("msg_error_config_titulo"),
                tr("msg_error_config", ruta=config_manager.config_path, error=error),
            )
            return False

    @staticmethod
    def _attach_player_module(ventana) -> None:
        try:
            from meisplayer.integration import integrar_reproductor

            integrar_reproductor(ventana)
        except Exception:
            log.exception("Reproductor no disponible")
