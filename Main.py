import json
import os
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from ui.startup_splash import StartupSplash
from ui.theme_manager import theme_manager
from ui.styles import (
    apply_dark_theme,
    aplicar_barra_titulo_oscura,
    instalar_filtro_barra_titulo,
)
from Conf_idioma.idioma_manager import (
    idioma_esta_configurado,
    tr,
)


MINIMUM_SPLASH_DURATION_MS = 4000


def abrir_principal(app=None):
    from VentanaPrincipal import MusicApp

    app = app or QApplication.instance()
    ventana = MusicApp()
    _integrar_reproductor(ventana)
    ventana.cargar_ultima_busqueda()
    ventana.show()
    app._mei_main_window = ventana
    return ventana


def _integrar_reproductor(ventana):
    """Añade la pestaña del reproductor (meisplayer/). Nunca rompe el arranque."""
    try:
        from meisplayer.integration import integrar_reproductor

        integrar_reproductor(ventana)
    except Exception:
        import logging

        logging.getLogger("meisplayer").exception("Reproductor no disponible")


def _ruta_archivo_inicio(nombre):
    if getattr(sys, "frozen", False):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, nombre)


def _configuracion_api_completa(ruta_config):
    if not os.path.exists(ruta_config):
        return False

    with open(ruta_config, "r", encoding="utf-8") as config_file:
        config_data = json.load(config_file)
    if not isinstance(config_data, dict):
        raise ValueError("El archivo de configuración no contiene un objeto JSON.")
    if config_data.get("API_KEYS_SETUP_PENDING"):
        return False
    mode = config_data.get("SPOTIFY_MODE", "api")
    if mode == "scraping":
        return True
    if mode != "api":
        raise ValueError("El modo de Spotify configurado no es válido.")

    return all(
        isinstance(config_data.get(key), str) and config_data[key].strip()
        for key in ("CLIENT_ID", "CLIENT_SECRET")
    )


def _preparar_ventana(ventana, app):
    ventana.setWindowOpacity(0.0)
    ventana.show()
    ventana.repaint()
    app.processEvents()


def _programar_apertura(ventana, splash, app):
    def finish_startup():
        ventana.setWindowOpacity(1.0)
        splash.close()
        ventana.raise_()
        ventana.activateWindow()
        QTimer.singleShot(
            0,
            lambda: aplicar_barra_titulo_oscura(ventana),
        )

    QTimer.singleShot(
        splash.remaining_duration_ms(MINIMUM_SPLASH_DURATION_MS),
        finish_startup,
    )


def _abrir_seleccion_idioma(app):
    """Muestra la ventana de selección de idioma (modal, no bloquea el arranque)."""
    from Conf_idioma.seleccion_idioma import SeleccionIdioma

    resultado = {"continuar": False}

    def al_elegir(_codigo):
        resultado["continuar"] = True

    dialogo = SeleccionIdioma(on_seleccion_callback=al_elegir)
    app._mei_idioma_window = dialogo
    dialogo.exec()
    return resultado["continuar"]


def iniciar_app():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Mei's Player")
    app.setQuitOnLastWindowClosed(False)
    try:
        selected_theme = theme_manager.load_selected_theme()
        apply_dark_theme(app, selected_theme.theme_id)
    except (OSError, ValueError) as error:
        QMessageBox.critical(
            None,
            tr("msg_error_tema_titulo"),
            tr("msg_error_tema", error=error),
        )
        return 1
    instalar_filtro_barra_titulo(app)

    applying_changes = "--aplicar-cambios" in sys.argv[1:]

    if not idioma_esta_configurado():
        if not _abrir_seleccion_idioma(app):
            return 0

    splash = StartupSplash()
    if applying_changes:
        splash.set_status(tr("splash_aplicando_cambios"))
    app._mei_startup_splash = splash
    splash.show()
    app.processEvents()

    from Downloader import obtener_ruta_config

    config_path = obtener_ruta_config()
    try:
        config_completa = _configuracion_api_completa(config_path)
    except (OSError, ValueError) as error:
        splash.close()
        QMessageBox.critical(
            None,
            tr("msg_error_config_titulo"),
            tr("msg_error_config", ruta=config_path, error=error),
        )
        return 1

    if config_completa:
        cache_exists = os.path.exists(_ruta_archivo_inicio("ultima_busqueda.json"))
        if cache_exists and not applying_changes:
            splash.set_status(tr("splash_cargando_backup"))
            app.processEvents()

        from VentanaPrincipal import MusicApp

        ventana = MusicApp()
        _integrar_reproductor(ventana)
        if cache_exists:
            ventana.cargar_ultima_busqueda()
        if not applying_changes:
            splash.set_status(tr("splash_abriendo"))
        app._mei_main_window = ventana

    else:
        from VentanaConfig import ConfigApp

        ventana = ConfigApp(
            on_save_callback=lambda: abrir_principal(app),
            on_cancel_callback=app.quit,
        )
        app._mei_config_window = ventana

    _preparar_ventana(ventana, app)
    splash.start_minimum_duration()
    _programar_apertura(ventana, splash, app)
    return app.exec()


if __name__ == "__main__":
    sys.exit(iniciar_app())