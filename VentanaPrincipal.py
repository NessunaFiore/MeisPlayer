# VentanaPrincipal.py
import ctypes
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from winotify import Notification, audio
from PySide6.QtCore import (
    QObject,
    QSize,
    Qt,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QAction,
    QIcon,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QMainWindow,
    QMenu,
    QMessageBox,
    QSystemTrayIcon,
)

from Conf_idioma.idioma_manager import tr
from Downloader import (
    MODO_API,
    MODO_SIN_API,
    MusicDownloader,
    guardar_ultima_carpeta,
    guardar_modo_spotify,
    guardar_ultimo_formato,
    obtener_ultima_carpeta,
    obtener_ruta_config,
)
from DownloaderYT import MusicDownloaderYT
from VentanaConfig import ConfigApp
from meisplayer.core.backup_loader import BackgroundBackupLoader
from meisplayer.app.window_config import WindowBounds
from meisplayer.core.ytdlp_updater import YtDlpUpdaterService
from meisplayer.library.history_service import (
    DownloadHistoryEntry,
    DownloadHistoryService,
)
from meisplayer.player.stream_resolver import stream_resolver
from ui.styles import (
    THEME_DARK,
    animate_dark_theme,
    aplicar_barra_titulo_oscura,
    apply_dark_theme,
    cargar_pixmap,
    descargar_caratula,
    resource_path,
)
from ui.theme_manager import theme_manager
from ui.interfaz_principal import UiVentanaPrincipal


class UiDispatcher(QObject):
    requested = Signal(object, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.requested.connect(
            self._execute,
            Qt.ConnectionType.QueuedConnection,
        )

    @Slot(object, object)
    def _execute(self, callback, args):
        callback(*args)

    def post(self, callback, *args):
        self.requested.emit(callback, args)


class MusicApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("app_titulo"))
        layout_mode = theme_manager.current_theme.layout
        if layout_mode == "vinyl":
            self.setWindowFlags(
                Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
            )
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self._window_bounds = WindowBounds.for_layout(layout_mode)
        self._window_bounds.apply_to(self)

        self._centrado_inicial = False
        self._single_instance_guard = None
        self._backup_loader = None
        self.ytdlp_updater = None
        self._theme = dict(THEME_DARK)
        self._force_exit = False
        self.icon_path = resource_path(os.path.join("recursos", "imagenes", "Mei.ico"))
        if os.path.exists(self.icon_path):
            self.setWindowIcon(QIcon(self.icon_path))

        self._dispatcher = UiDispatcher(self)
        self.downloader_sp = MusicDownloader()
        self.downloader_yt = MusicDownloaderYT()
        self._cover_pool = ThreadPoolExecutor(
            max_workers=4,
            thread_name_prefix="covers",
        )
        self.songs = []
        self.items_ui = []
        self.ultima_ruta = obtener_ultima_carpeta()
        self.pausado = False
        self.descargando = False
        self._stop_download_event = threading.Event()
        self.progreso_actual = 0
        self.progreso_total = 0

        if getattr(sys, "frozen", False):
            base_path = os.path.dirname(sys.executable)
        else:
            base_path = os.path.dirname(os.path.abspath(__file__))
        self.ruta_cache = os.path.join(base_path, "ultima_busqueda.json")
        self.download_history_service = DownloadHistoryService(
            legacy_path=os.path.join(base_path, "historial.json"),
            parent=self,
        )
        self._ultima_url_buscada = ""
        self._cache_timer = QTimer(self)
        self._cache_timer.setSingleShot(True)
        self._cache_timer.setInterval(3000)
        self._cache_timer.timeout.connect(self.guardar_busqueda)

        self._create_widgets()
        self._create_tray_icon()
        self._progress_timer = QTimer(self)
        self._progress_timer.setInterval(100)
        self._progress_timer.timeout.connect(self.list_view.viewport().update)
        if getattr(self, "vinyl_ui", None) is not None:
            self._progress_timer.timeout.connect(self.vinyl_ui.refresh)

    def set_single_instance_guard(self, guard):
        self._single_instance_guard = guard

    def _create_widgets(self):
        self.ui = UiVentanaPrincipal(self)
        self.ui.setup_ui()
        self._aplicar_textos()

    def _aplicar_textos(self):
        self.setWindowTitle(tr("app_titulo"))
        if hasattr(self, "btn_buscar"):
            self.btn_buscar.setText(tr("btn_buscar"))
        if hasattr(self, "btn_limpiar"):
            self.btn_limpiar.setText(tr("btn_limpiar"))
        if hasattr(self, "btn_descargar"):
            self.btn_descargar.setText(tr("btn_descargar"))
        if hasattr(self, "btn_pausar"):
            self.btn_pausar.setText(tr("btn_pausar"))
        if hasattr(self, "btn_detener"):
            self.btn_detener.setText(tr("btn_detener"))
        if hasattr(self, "btn_seleccionar_todo"):
            self.btn_seleccionar_todo.setText(tr("btn_seleccionar_todo"))
        self._actualizar_contador_canciones()

    def _select_page(self, page_index):
        if 0 <= page_index < self.page_stack.count():
            self.page_stack.setCurrentIndex(page_index)
            if page_index < len(self.nav_buttons):
                self.nav_buttons[page_index].setChecked(True)

    def _select_page_widget(self, widget):
        if widget is None or not hasattr(self, "page_stack"):
            return
        idx = self.page_stack.indexOf(widget)
        if idx >= 0:
            self._select_page(idx)

    def cambiar_idioma(self, codigo):
        from Conf_idioma.idioma_manager import guardar_idioma, obtener_idioma

        if obtener_idioma() == codigo:
            return

        respuesta = QMessageBox.question(
            self,
            tr("configuracion_idioma_reiniciar_titulo"),
            tr("configuracion_idioma_reiniciar_msg"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if respuesta != QMessageBox.StandardButton.Yes:
            return

        try:
            guardar_idioma(codigo)
        except Exception as error:
            QMessageBox.critical(self, tr("config_error_titulo"), str(error))
            return

        if getattr(sys, "frozen", False):
            command = [sys.executable, "--aplicar-cambios"]
            working_directory = os.path.dirname(sys.executable)
        else:
            main_path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "Main.py",
            )
            command = [sys.executable, main_path, "--aplicar-cambios"]
            working_directory = os.path.dirname(main_path)

        try:
            if self._single_instance_guard is not None:
                self._single_instance_guard.release()
            subprocess.Popen(command, cwd=working_directory)
            self.salir_programa()
        except Exception as error:
            QMessageBox.critical(self, tr("config_error_titulo"), str(error))

    def seleccionar_tema(self, theme_id):
        target_theme = theme_manager.get_theme(theme_id)
        current_theme = theme_manager.current_theme

        if current_theme.theme_id == target_theme.theme_id:
            return

        requires_restart = (
            current_theme.layout == "vinyl" or target_theme.layout == "vinyl"
        )
        if not requires_restart:
            try:
                theme_manager.select_theme(target_theme.theme_id)
                app = QApplication.instance()
                if app is not None:
                    animate_dark_theme(app, target_theme.theme_id)
                self._theme = dict(THEME_DARK)
                self.list_view.viewport().update()
            except (OSError, ValueError) as error:
                QMessageBox.critical(
                    self,
                    tr("msg_tema_error_titulo"),
                    tr("msg_tema_error", error=error),
                )
            return

        if self.descargando:
            response = QMessageBox.question(
                self,
                tr("msg_tema_reiniciar_titulo"),
                tr("msg_tema_reiniciar"),
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if response != QMessageBox.StandardButton.Yes:
                return

        prev_theme_id = current_theme.theme_id
        if getattr(sys, "frozen", False):
            command = [sys.executable, "--aplicar-cambios"]
            working_directory = os.path.dirname(sys.executable)
        else:
            main_path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "Main.py",
            )
            command = [sys.executable, main_path, "--aplicar-cambios"]
            working_directory = os.path.dirname(main_path)

        try:
            theme_manager.select_theme(target_theme.theme_id)
            if self._single_instance_guard is not None:
                self._single_instance_guard.release()
            subprocess.Popen(command, cwd=working_directory)
        except (OSError, ValueError) as error:
            restore_error = None
            try:
                theme_manager.select_theme(prev_theme_id)
            except (OSError, ValueError) as rollback_error:
                restore_error = rollback_error
            message = tr("msg_tema_error", error=error)
            if restore_error is not None:
                message += tr("msg_tema_error_rollback", error=restore_error)
            QMessageBox.critical(
                self, tr("msg_tema_error_titulo"), message
            )
            return

        self.salir_programa()

    def aplicar_rgb_personalizado(self, primary_hex: str, secondary_hex: str):
        try:
            theme_manager.set_custom_rgb(primary_hex, secondary_hex, save=True)
            app = QApplication.instance()
            if app is not None:
                apply_dark_theme(app, theme_manager.CUSTOM_RGB_ID)
            self._theme = dict(THEME_DARK)
            self.list_view.viewport().update()
        except (OSError, ValueError) as error:
            QMessageBox.warning(
                self,
                tr("msg_tema_error_titulo"),
                tr("msg_tema_error", error=error),
            )

    def restablecer_rgb_personalizado(self):
        try:
            theme_manager.reset_custom_rgb()
            app = QApplication.instance()
            if app is not None:
                apply_dark_theme(app, theme_manager.CUSTOM_RGB_ID)
            self._theme = dict(THEME_DARK)
            self.list_view.viewport().update()
        except (OSError, ValueError) as error:
            QMessageBox.warning(
                self,
                tr("msg_tema_error_titulo"),
                tr("msg_tema_error", error=error),
            )

    def preparar_y_mostrar_centrada(self, on_visible=None):
        from meisplayer.app.window_config import WindowPositioner

        self._centrado_inicial = True
        WindowPositioner.show_centered_without_flicker(
            self,
            on_before_reveal=lambda: aplicar_barra_titulo_oscura(self),
            on_visible=on_visible,
        )

    def showEvent(self, event):
        super().showEvent(event)
        if not self._centrado_inicial:
            self._centrado_inicial = True
            self._centrar_en_pantalla()

    def _centrar_en_pantalla(self):
        from meisplayer.app.window_config import WindowPositioner

        WindowPositioner.center_on_screen(self)

    @Slot()
    def enfocar_instancia_existente(self):
        from meisplayer.app.window_config import WindowPositioner

        WindowPositioner.focus_existing_window(self)

    def _create_tray_icon(self):
        self.tray_icon = QSystemTrayIcon(self)
        if os.path.exists(self.icon_path):
            self.tray_icon.setIcon(QIcon(self.icon_path))
        self.tray_icon.setToolTip(tr("app_titulo"))
        menu = QMenu(self)
        self.action_show = QAction(tr("tray_abrir"), self)
        self.action_show.triggered.connect(self.mostrar_ventana)
        menu.addAction(self.action_show)
        self.action_pause = QAction(tr("tray_pausar"), self)
        self.action_pause.triggered.connect(self.forzar_pausa)
        menu.addAction(self.action_pause)
        self.action_resume = QAction(tr("tray_reanudar"), self)
        self.action_resume.triggered.connect(self.forzar_reanudar)
        menu.addAction(self.action_resume)
        menu.addSeparator()
        action_exit = QAction(tr("tray_salir"), self)
        action_exit.triggered.connect(self.salir_programa)
        menu.addAction(action_exit)
        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self._tray_activated)
        self._update_tray_actions()

    def _tray_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.mostrar_ventana()

    def _indice_de(self, song):
        for index, candidate in enumerate(self.songs):
            if candidate is song:
                return index
        return -1

    def _request_cover(self, index, url):
        if index >= len(self.songs):
            return
        song = self.songs[index]
        if not url:
            try:
                self._cover_pool.submit(
                    self._lookup_preview_cover,
                    song,
                    dict(song),
                    self.downloader_sp,
                )
            except RuntimeError:
                pass
            return

        def loaded(path):
            self._dispatcher.post(self._apply_cover, song, url, path)

        descargar_caratula(url, loaded)

    def _precargar_portadas(self):
        for index, (song, item) in enumerate(zip(self.songs, self.items_ui)):
            if item.get("cover_pixmap") is not None or item.get("cover_requested"):
                continue
            item["cover_requested"] = True
            self._request_cover(index, song.get("cover_url"))

    def _lookup_preview_cover(self, song, snapshot, downloader):
        if self._indice_de(song) < 0:
            return
        try:
            metadata = downloader.obtener_metadatos_preview(snapshot)
        except Exception as error:
            print(
                f"No se pudo buscar la portada de "
                f"'{snapshot.get('name', 'canción')}' en YouTube Music: {error}"
            )
            return

        if metadata:
            self._dispatcher.post(
                self._apply_preview_metadata,
                song,
                snapshot,
                metadata,
            )

    def _apply_preview_metadata(self, song, snapshot, metadata):
        index = self._indice_de(song)
        if index < 0:
            return
        if any(
            song.get(key) != snapshot.get(key)
            for key in ("name", "artist", "url", "duration_ms")
        ):
            return

        song.update(metadata)
        self.model.refresh_row(index)
        if song.get("cover_url"):
            self._request_cover(index, song["cover_url"])
        self._cache_timer.start()

    def _apply_cover(self, song, url, path):
        if path is None:
            return
        index = self._indice_de(song)
        if index < 0 or index >= len(self.items_ui):
            return
        if song.get("cover_url") != url:
            return
        cover_size = (
            QSize(260, 260)
            if theme_manager.current_theme.layout == "vinyl"
            else QSize(48, 48)
        )
        pixmap = cargar_pixmap(path, cover_size)
        if pixmap.isNull():
            return
        self.items_ui[index]["cover_pixmap"] = pixmap
        self.model.refresh_row(index)
        if getattr(self, "vinyl_ui", None) is not None:
            self.vinyl_ui.refresh()

    def actualizar_estado(self, texto_izq=None, texto_der=None):
        if texto_izq is not None:
            self.lbl_estado_izq.setText(texto_izq)
        if texto_der is not None:
            self.lbl_estado_der.setText(texto_der)

    def _actualizar_contador_canciones(self):
        total = len(self.songs)
        clave = "lbl_lista_count_uno" if total == 1 else "lbl_lista_count_varias"
        self.lbl_lista_count.setText(tr(clave, n=total))

    def enviar_notificacion(self, titulo, mensaje):
        if not os.path.isfile(self.icon_path):
            print(f"No se encontró el icono para la notificación: {self.icon_path}")
            return

        try:
            notification = Notification(
                app_id=tr("app_titulo"),
                title=titulo,
                msg=mensaje,
                icon=self.icon_path,
            )
            notification.set_audio(audio.Default, loop=False)
            notification.show()
        except Exception as error:
            print(f"No se pudo mostrar la notificación: {error}")

    def notificar_minimizado(self):
        self.enviar_notificacion(
            tr("tray_minimizado_titulo"),
            tr("tray_minimizado_msg"),
        )

    def cambiar_formato(self, formato):
        guardar_ultimo_formato(formato)

    def ocultar_ventana(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.salir_programa()
            return
        self.hide()
        if not self.tray_icon.isVisible():
            self.tray_icon.show()
        self.notificar_minimizado()
        self.actualizar_tooltip()

    def mostrar_ventana(self):
        self.tray_icon.show()
        self.enfocar_instancia_existente()

    def salir_programa(self):
        self._force_exit = True
        if self._backup_loader is not None:
            self._backup_loader.cancel()
        if getattr(self, "web_search_view", None) is not None:
            self.web_search_view.stop_preview()
        stream_resolver.cleanup_temp_files()
        if self._single_instance_guard is not None:
            self._single_instance_guard.release()
        self._cover_pool.shutdown(wait=False, cancel_futures=True)
        self.tray_icon.hide()
        self.close()
        QApplication.instance().quit()

    def forzar_pausa(self):
        if self.descargando and not self.pausado:
            self.toggle_pausa()

    def forzar_reanudar(self):
        if self.descargando and self.pausado:
            self.toggle_pausa()

    def _update_tray_actions(self):
        stop_requested = self._stop_download_event.is_set()
        self.action_pause.setEnabled(
            self.descargando and not self.pausado and not stop_requested
        )
        self.action_resume.setEnabled(
            self.descargando and self.pausado and not stop_requested
        )

    def actualizar_tooltip(self):
        if self.descargando and self.progreso_total > 0:
            tooltip = tr(
                "tray_tooltip_descargando",
                actual=self.progreso_actual,
                total=self.progreso_total,
            )
        else:
            tooltip = tr("tray_tooltip_espera")
        self.tray_icon.setToolTip(tooltip)
        self._update_tray_actions()

    def cargar_ultima_busqueda_async(self):
        if self._backup_loader is not None:
            self._backup_loader.cancel()

        loader = BackgroundBackupLoader(self.ruta_cache, parent=self)
        loader.loaded.connect(self._on_backup_cargado)
        loader.failed.connect(self._on_backup_error)
        self._backup_loader = loader
        loader.start()

    @Slot(list)
    def _on_backup_cargado(self, songs):
        if self._force_exit or self.songs:
            return
        self.songs = songs
        self.actualizar_lista_visual(self.songs)
        self.actualizar_estado(tr("estado_cache_cargada", n=len(self.songs)))

    @Slot(str)
    def _on_backup_error(self, error_text):
        if self._force_exit:
            return
        self.actualizar_estado(
            tr("estado_cache_lectura_error", error=error_text)
        )

    def cargar_ultima_busqueda(self):
        self.cargar_ultima_busqueda_async()

    def guardar_busqueda(self):
        try:
            with open(self.ruta_cache, "w", encoding="utf-8") as cache_file:
                json.dump(self.songs, cache_file, ensure_ascii=False, indent=4)
        except OSError as error:
            print(f"No se pudo guardar la caché: {error}")

    def limpiar_busqueda(self):
        if not self.songs:
            return
        answer = QMessageBox.question(
            self,
            tr("msg_limpiar_titulo"),
            tr("msg_limpiar_pregunta"),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.songs = []
        self.items_ui = []
        self.model.set_records(self.songs, self.items_ui)
        if getattr(self, "vinyl_ui", None) is not None:
            self.vinyl_ui.set_songs(self.songs, self.items_ui)
        self._actualizar_contador_canciones()
        self._actualizar_reportes()
        self.list_view.scrollToTop()
        try:
            if os.path.exists(self.ruta_cache):
                os.remove(self.ruta_cache)
        except OSError as error:
            QMessageBox.warning(
                self,
                tr("msg_limpiar_error_titulo"),
                tr("msg_limpiar_error", error=error),
            )
        self.actualizar_estado(tr("estado_busqueda_limpiada"), "")

    def cambiar_api_keys(self):
        answer = QMessageBox.question(
            self,
            tr("msg_cambiar_api_titulo"),
            tr("msg_cambiar_api_pregunta"),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        if not self._marcar_api_keys_pendientes():
            return

        self.config_window = ConfigApp(
            on_save_callback=self._credenciales_actualizadas,
            on_cancel_callback=self.salir_programa,
        )
        self.config_window.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.config_window.show()
        self.tray_icon.hide()
        self._force_exit = True
        try:
            self.close()
        finally:
            self._force_exit = False
        QTimer.singleShot(0, self.config_window.mostrar_tutorial)

    def cambiar_modo_spotify(self, mode):
        if mode not in (MODO_API, MODO_SIN_API):
            QMessageBox.warning(
                self,
                tr("msg_modo_invalido_titulo"),
                tr("msg_modo_invalido"),
            )
            return

        try:
            downloader = MusicDownloader(mode=mode)
            guardar_modo_spotify(mode)
        except (OSError, ValueError, RuntimeError) as error:
            QMessageBox.warning(
                self,
                tr("msg_modo_error_titulo"),
                tr("msg_modo_error", error=error),
            )
            self.configuracion_page.set_spotify_mode(self.downloader_sp.mode)
            return

        self.downloader_sp = downloader
        self.configuracion_page.set_spotify_mode(mode)
        QMessageBox.information(
            self,
            tr("msg_modo_actualizado_titulo"),
            tr("msg_modo_actualizado_api")
            if mode == MODO_API
            else tr("msg_modo_actualizado_sin_api"),
        )

    def _marcar_api_keys_pendientes(self):
        config_path = obtener_ruta_config()
        config_data = {}
        try:
            if os.path.exists(config_path):
                with open(config_path, "r", encoding="utf-8") as config_file:
                    config_data = json.load(config_file)
                if not isinstance(config_data, dict):
                    raise ValueError("El archivo de configuración no es válido.")

            config_data["API_KEYS_SETUP_PENDING"] = True
            with open(config_path, "w", encoding="utf-8") as config_file:
                json.dump(config_data, config_file, indent=4)
        except (OSError, ValueError) as error:
            QMessageBox.critical(
                self,
                tr("config_error_titulo"),
                tr("msg_cambiar_api_error_prep", error=error),
            )
            return False
        return True

    def _credenciales_actualizadas(self):
        try:
            self.downloader_sp = MusicDownloader()
        except Exception as error:
            QMessageBox.critical(
                self.config_window,
                tr("config_error_titulo"),
                tr("msg_backend_error", error=error),
            )
            self.mostrar_ventana()
            return
        self.configuracion_page.set_spotify_mode(self.downloader_sp.mode)
        self.mostrar_ventana()

    def toggle_pausa(self):
        if self._stop_download_event.is_set():
            return
        self.pausado = not self.pausado
        if self.pausado:
            self.btn_pausar.setText(tr("btn_reanudar"))
        else:
            self.btn_pausar.setText(tr("btn_pausar"))
        self.actualizar_tooltip()

    def iniciar_busqueda(self):
        url = self.url_entry.text().strip()
        if not url:
            QMessageBox.warning(
                self,
                tr("msg_url_vacia_titulo"),
                tr("msg_url_vacia"),
            )
            return
        self.btn_buscar.setEnabled(False)
        self.btn_limpiar.setEnabled(False)
        self._ultima_url_buscada = url
        threading.Thread(
            target=self._buscar_en_hilo,
            args=(url,),
            daemon=True,
        ).start()

    def _buscar_en_hilo(self, url):
        try:
            if "youtube.com" in url or "youtu.be" in url:
                self._dispatcher.post(
                    self.actualizar_estado,
                    tr("estado_buscando_yt"),
                    "",
                )
                canciones = self.downloader_yt.search_songs(url)
                desde_scraping = False
            else:
                if self.downloader_sp.mode == MODO_SIN_API:
                    self._dispatcher.post(
                        self.actualizar_estado,
                        tr("estado_leyendo_playlist"),
                        "",
                    )
                    canciones = self.downloader_sp.search_songs(url)
                    desde_scraping = True
                else:
                    self._dispatcher.post(
                        self.actualizar_estado,
                        tr("estado_buscando_spotify"),
                        "",
                    )
                    try:
                        canciones = self.downloader_sp.search_songs(url)
                    except Exception as error:
                        if self.downloader_sp.scraper_sin_api.supports_url(url):
                            self._dispatcher.post(
                                self._ofrecer_scraping_sin_api,
                                url,
                                error,
                            )
                            return
                        raise
                    if (
                        not canciones
                        and self.downloader_sp.scraper_sin_api.supports_url(url)
                    ):
                        self._dispatcher.post(
                            self._ofrecer_scraping_sin_api,
                            url,
                            RuntimeError(
                                "La API no devolvió canciones para este recurso."
                            ),
                        )
                        return
                    desde_scraping = False
            self._dispatcher.post(
                self._actualizar_lista_y_visual,
                canciones,
                desde_scraping,
            )
        except Exception as error:
            self._dispatcher.post(self._busqueda_fallida, error)

    def _ofrecer_scraping_sin_api(self, url, error):
        answer = QMessageBox.question(
            self,
            tr("msg_scraping_titulo"),
            tr("msg_scraping_pregunta", error=error),
        )
        if answer != QMessageBox.StandardButton.Yes:
            self._busqueda_fallida(error)
            return

        try:
            downloader = MusicDownloader(mode=MODO_SIN_API)
            guardar_modo_spotify(MODO_SIN_API)
        except (OSError, ValueError, RuntimeError) as save_error:
            QMessageBox.critical(
                self,
                tr("msg_modo_error_titulo"),
                tr("msg_scraping_error_modo", error=save_error),
            )
            self._busqueda_fallida(save_error)
            return

        self.downloader_sp = downloader
        self.configuracion_page.set_spotify_mode(MODO_SIN_API)
        self._buscar_playlist_sin_api(url)

    def _buscar_playlist_sin_api(self, url):
        self.actualizar_estado(tr("estado_leyendo_playlist"), "")
        threading.Thread(
            target=self._buscar_playlist_sin_api_en_hilo,
            args=(url,),
            daemon=True,
        ).start()

    def _buscar_playlist_sin_api_en_hilo(self, url):
        try:
            canciones = self.downloader_sp.search_songs(url)
            self._dispatcher.post(
                self._actualizar_lista_y_visual,
                canciones,
                True,
            )
        except Exception as error:
            self._dispatcher.post(self._busqueda_fallida, error)

    def _busqueda_fallida(self, error):
        self.actualizar_estado(
            tr("estado_error_busqueda", error=error),
            "",
        )
        self.btn_buscar.setEnabled(True)
        self.btn_limpiar.setEnabled(True)

    @staticmethod
    def _marcar_fuente_publica(song):
        if song.get("album") == "Desconocido":
            url = song.get("url", "")
            if "open.spotify.com/playlist/" in url:
                song["metadata_source"] = "spotify_public_playlist"
            elif "open.spotify.com/album/" in url:
                song["metadata_source"] = "spotify_public_album"

    def _crear_modelo_item(self, index, song=None):
        song = song if song is not None else self.songs[index]
        self._marcar_fuente_publica(song)
        error_reason = song.get("_download_error")
        return {
            "index": index,
            "selected": True,
            "state": "error" if error_reason else "pending",
            "started_at": None,
            "cover_pixmap": None,
            "cover_requested": False,
            "error_reason": error_reason,
        }

    def _actualizar_lista_y_visual(
        self,
        canciones,
        desde_scraping=False,
    ):
        if not canciones:
            self.actualizar_estado(tr("estado_sin_canciones"), "")
            self.btn_buscar.setEnabled(True)
            self.btn_limpiar.setEnabled(True)
            return

        nuevas_canciones = list(canciones)
        nuevas_items = [
            self._crear_modelo_item(index, song)
            for index, song in enumerate(nuevas_canciones)
        ]
        self.songs = nuevas_canciones + self.songs
        self.items_ui = nuevas_items + self.items_ui
        for index, item in enumerate(self.items_ui):
            item["index"] = index

        self.model.set_records(self.songs, self.items_ui)
        if getattr(self, "vinyl_ui", None) is not None:
            self.vinyl_ui.set_songs(
                self.songs,
                self.items_ui,
                current_index=0,
                animate=True,
            )
        self._actualizar_contador_canciones()
        self._actualizar_reportes()
        self._precargar_portadas()
        if desde_scraping:
            mensaje_estado = tr(
                "estado_playlist_publica",
                n=len(canciones),
            )
        else:
            mensaje_estado = tr(
                "estado_nuevas_canciones",
                n=len(canciones),
                total=len(self.songs),
            )
        self.actualizar_estado(mensaje_estado, "")
        self.list_view.scrollToTop()
        self.btn_buscar.setEnabled(True)
        self.btn_limpiar.setEnabled(True)
        self.guardar_busqueda()
        self.url_entry.clear()

    def actualizar_lista_visual(self, canciones):
        self.items_ui = [
            self._crear_modelo_item(index)
            for index in range(len(canciones))
        ]
        self.model.set_records(self.songs, self.items_ui)
        if getattr(self, "vinyl_ui", None) is not None:
            self.vinyl_ui.set_songs(self.songs, self.items_ui)
        self._actualizar_contador_canciones()
        self._actualizar_reportes()
        self._precargar_portadas()
        self.list_view.scrollToTop()

    def descargar_resultado_web(self, song: dict):
        if self.descargando:
            QMessageBox.information(
                self,
                "Descarga en curso",
                "Espera a que termine la descarga actual antes de iniciar otra.",
            )
            return

        carpeta = QFileDialog.getExistingDirectory(
            self,
            tr("msg_carpeta_titulo"),
            self.ultima_ruta,
        )
        if not carpeta:
            return
        self.ultima_ruta = carpeta
        guardar_ultima_carpeta(carpeta)

        web_view = getattr(self, "web_search_view", None)
        formato = (
            web_view.selected_format()
            if web_view is not None and hasattr(web_view, "selected_format")
            else self.combo_formato.currentText()
        )
        if web_view is not None:
            web_view.lbl_status.setText(f"Descargando '{song.get('name', '')}' ({formato.upper()})...")
            web_view.set_download_progress(
                f"{song.get('name', '')} ({formato.upper()})",
                0,
                "",
                "Iniciando descarga...",
            )

        threading.Thread(
            target=self._descargar_individual_en_hilo,
            args=(dict(song), formato, carpeta, song.get("origin", "web_search")),
            name="single-download",
            daemon=True,
        ).start()

    def redescargar_desde_historial(self, entry: DownloadHistoryEntry):
        if not entry.source_url:
            return
        if entry.origin == "migrated" or (
            "playlist" in entry.source_url or "album" in entry.source_url
        ):
            self._select_page_widget(getattr(self, "download_page", None))
            if hasattr(self, "btn_dl_mode_url"):
                self.btn_dl_mode_url.setChecked(True)
                self.download_stack.setCurrentIndex(0)
            self.url_entry.setText(entry.source_url)
            if self.btn_buscar.isEnabled():
                self.iniciar_busqueda()
            return

        self._select_page_widget(getattr(self, "download_page", None))
        if hasattr(self, "btn_dl_mode_web"):
            self.btn_dl_mode_web.setChecked(True)
            self.download_stack.setCurrentIndex(1)

        song = {
            "name": entry.title,
            "artist": entry.artist,
            "url": entry.source_url,
            "cover_url": entry.cover_url,
            "ytmusic_id": entry.ytmusic_id,
            "origin": entry.origin or "url",
        }
        self.descargar_resultado_web(song)

    def _descargar_individual_en_hilo(self, song, formato, carpeta_destino, origin):
        title = f"{song.get('name', 'Canción')} ({formato.upper()})"

        def _on_progress(pct: int, speed_str: str, status: str):
            label = "Convirtiendo audio..." if status == "converting" else "Descargando"
            self._dispatcher.post(
                self._actualizar_progreso_descarga_web,
                title,
                pct,
                speed_str,
                label,
                False,
            )

        path, error_reason = self._ejecutar_descarga_con_reintento_ytdlp(
            song, formato, carpeta_destino, progress_callback=_on_progress
        )
        if path and os.path.isfile(path):
            self._descargar_lrc_si_corresponde(song, path)
        self._dispatcher.post(
            self._registrar_descarga_en_historial,
            song,
            formato,
            path,
            error_reason,
            origin,
        )
        self._dispatcher.post(
            self._notificar_descarga_individual,
            song,
            path,
            error_reason,
        )

    @staticmethod
    def _descargar_lrc_si_corresponde(song: dict, audio_path: str) -> None:
        """Guarda el archivo .lrc junto a la canción descargada si el check está activo."""
        from PySide6.QtCore import QSettings

        s = QSettings("MeiPlayer", "MeiPlayer")
        raw = s.value("download_with_lrc", True)
        enabled = (
            raw.strip().lower() in ("1", "true", "yes", "on")
            if isinstance(raw, str)
            else bool(raw)
        )
        if not enabled:
            return
        lrc_path = os.path.splitext(audio_path)[0] + ".lrc"
        if os.path.isfile(lrc_path):
            return
        try:
            from meisplayer.lyrics import fetch_lrclib_lyrics

            artist = str(song.get("artist") or "")
            title = str(song.get("name") or "")
            dur_s = float(song.get("duration_ms") or 0) / 1000.0
            res = fetch_lrclib_lyrics(artist, title, dur_s)
            if res is not None and res.doc.is_synced:
                lines_out = []
                for ln in res.doc.lines:
                    ms = max(0, int(ln.time_ms))
                    mm = ms // 60000
                    ss = (ms % 60000) / 1000.0
                    lines_out.append(f"[{mm:02d}:{ss:05.2f}]{ln.text}")
                if lines_out:
                    with open(lrc_path, "w", encoding="utf-8") as f:
                        f.write("\n".join(lines_out) + "\n")
        except Exception:
            pass

    def _actualizar_progreso_descarga_web(self, title, pct, speed_str, status_text, is_error):
        web_view = getattr(self, "web_search_view", None)
        if web_view is not None and hasattr(web_view, "set_download_progress"):
            web_view.set_download_progress(title, pct, speed_str, status_text, is_error=is_error)

    def _notificar_descarga_individual(self, song, path, error_reason):
        title = song.get("name", "Canción")
        web_view = getattr(self, "web_search_view", None)
        if path:
            if web_view is not None:
                web_view.lbl_status.setText(f"Descargada: '{title}'.")
                web_view.set_download_progress(title, 100, "", "Completada", is_error=False)
            self.enviar_notificacion(
                tr("notif_descarga_titulo"),
                f"Se descargó '{title}'.",
            )
        else:
            if web_view is not None:
                web_view.lbl_status.setText(f"Error al descargar '{title}': {error_reason}")
                web_view.set_download_progress(
                    title, 0, "", f"Error: {error_reason}", is_error=True
                )
            QMessageBox.warning(
                self,
                "Error de descarga",
                f"No se pudo descargar '{title}':\n{error_reason}",
            )

    def _registrar_descarga_en_historial(
        self,
        song: dict,
        formato: str,
        path: Optional[str],
        error_reason: Optional[str],
        origin: str,
    ):
        self.download_history_service.record_download(
            title=song.get("name") or "Sin título",
            artist=song.get("artist") or "Desconocido",
            audio_format=formato,
            status="completed" if path else "failed",
            source_url=song.get("url") or "",
            file_path=path or "",
            cover_url=song.get("cover_url") or "",
            error_reason="" if path else (error_reason or tr("estado_error_item")),
            ytmusic_id=song.get("ytmusic_id") or "",
            origin=origin,
        )

    def _ejecutar_descarga_con_reintento_ytdlp(
        self, cancion, formato, carpeta_destino, progress_callback=None
    ):
        downloader = (
            self.downloader_yt
            if "youtube.com" in cancion.get("url", "")
            or "youtu.be" in cancion.get("url", "")
            else self.downloader_sp
        )

        def _intentar():
            try:
                if downloader is self.downloader_yt and progress_callback is not None:
                    p = downloader.download_song(
                        cancion, formato, carpeta_destino, progress_callback=progress_callback
                    )
                else:
                    p = downloader.download_song(cancion, formato, carpeta_destino)
                err = (
                    None
                    if p
                    else (
                        getattr(downloader, "last_error", None)
                        or tr("estado_error_item")
                    )
                )
                return p, err
            except Exception as exc:
                return None, str(exc)

        path, error_reason = _intentar()
        if path:
            return path, None

        updater = getattr(self, "ytdlp_updater", None)
        if updater is not None and YtDlpUpdaterService.is_youtube_breakage_error(
            error_reason
        ):
            self._dispatcher.post(
                self.actualizar_estado,
                None,
                "Actualizando yt-dlp y reintentando descarga...",
            )
            updated, _ver, _msg = updater.check_and_update_sync(auto_apply=True)
            if updated:
                path, error_reason = _intentar()
        return path, error_reason

    def toggle_all(self):
        nuevo_estado = not self.items_ui[0]["selected"] if self.items_ui else False
        for item in self.items_ui:
            item["selected"] = nuevo_estado
        self.model.refresh_all()

    def iniciar_descarga(self):
        canciones, ui_items = [], []
        for item in self.items_ui:
            if item["selected"]:
                canciones.append(self.songs[item["index"]])
                ui_items.append(item)

        if not canciones:
            QMessageBox.information(
                self,
                tr("msg_seleccion_titulo"),
                tr("msg_seleccion_vacia"),
            )
            return

        carpeta = QFileDialog.getExistingDirectory(
            self,
            tr("msg_carpeta_titulo"),
            self.ultima_ruta,
        )
        if not carpeta:
            return
        self.ultima_ruta = carpeta
        guardar_ultima_carpeta(carpeta)

        for item in self.items_ui:
            item["state"] = "pending"
            item["started_at"] = None
            item["error_reason"] = None
            self.songs[item["index"]].pop("_download_error", None)
        self.model.refresh_all()
        self._actualizar_reportes()

        self.descargando = True
        self.pausado = False
        self._stop_download_event.clear()
        self.progreso_total = len(canciones)
        self.progreso_actual = 0
        self.btn_descargar.setEnabled(False)
        self.btn_buscar.setEnabled(False)
        self.btn_limpiar.setEnabled(False)
        self.btn_pausar.setEnabled(True)
        self.btn_pausar.setText(tr("btn_pausar"))
        self.btn_detener.setEnabled(True)
        self.btn_detener.setText(tr("btn_detener"))
        self.scrollbar.setEnabled(False)
        self._progress_timer.start()
        self.actualizar_tooltip()

        threading.Thread(
            target=self._descargar_lote_en_hilo,
            args=(canciones, ui_items, self.combo_formato.currentText(), carpeta),
            daemon=True,
        ).start()

    def _descargar_lote_en_hilo(self, canciones, ui_items, formato, carpeta_destino):
        total = len(canciones)
        exitos, fallos = 0, 0
        detenida = False
        for idx, (cancion, ui_item) in enumerate(zip(canciones, ui_items)):
            while self.pausado and not self._stop_download_event.is_set():
                time.sleep(0.1)
            if self._stop_download_event.is_set():
                detenida = True
                break

            self.progreso_actual = idx + 1
            texto_izq = f"[{self.progreso_actual}/{total}] {cancion['name']}"
            self._dispatcher.post(self.actualizar_estado, texto_izq, None)
            self._dispatcher.post(
                self._actualizar_estado_ui,
                ui_item,
                "downloading",
            )
            self._dispatcher.post(self._centrar_cancion_en_lista, ui_item)

            path, error_reason = self._ejecutar_descarga_con_reintento_ytdlp(
                cancion, formato, carpeta_destino
            )
            self._dispatcher.post(
                self._registrar_descarga_en_historial,
                cancion,
                formato,
                path,
                error_reason,
                "url",
            )

            if path:
                exitos += 1
                self._dispatcher.post(
                    self._actualizar_estado_ui,
                    ui_item,
                    "completed",
                    True,
                )
            else:
                fallos += 1
                self._dispatcher.post(
                    self._actualizar_estado_ui,
                    ui_item,
                    "error",
                    False,
                    error_reason,
                )
            self._dispatcher.post(self.actualizar_tooltip)

        if self._stop_download_event.is_set():
            detenida = True
        self._dispatcher.post(self._descarga_terminada, exitos, fallos, detenida)

    def detener_descarga(self):
        if not self.descargando or self._stop_download_event.is_set():
            return
        self._stop_download_event.set()
        self.pausado = False
        self.btn_pausar.setEnabled(False)
        self.btn_pausar.setText(tr("btn_pausar"))
        self.btn_detener.setEnabled(False)
        self.btn_detener.setText(tr("btn_detener"))
        self.actualizar_estado(
            texto_der=tr("estado_detener_aviso")
        )
        self.actualizar_tooltip()

    def _centrar_cancion_en_lista(self, ui_item):
        if not self.descargando or not self.songs:
            return
        if getattr(self, "vinyl_ui", None) is not None:
            self.vinyl_ui.set_current_index(ui_item["index"], animate=True)
        index = self.model.index(ui_item["index"], 0)
        self.list_view.scrollTo(
            index,
            QAbstractItemView.ScrollHint.PositionAtCenter,
        )

    def _actualizar_estado_ui(
        self,
        ui_item,
        estado,
        desmarcar=False,
        error_reason=None,
    ):
        ui_item["state"] = estado
        ui_item["started_at"] = (
            time.monotonic() if estado == "downloading" else None
        )
        song = self.songs[ui_item["index"]]
        if estado == "error":
            ui_item["error_reason"] = (
                error_reason or tr("estado_error_item")
            )
            song["_download_error"] = ui_item["error_reason"]
        elif estado == "completed":
            ui_item["error_reason"] = None
            song.pop("_download_error", None)
        elif estado == "downloading":
            ui_item["error_reason"] = None
            song.pop("_download_error", None)
        if desmarcar:
            ui_item["selected"] = False
        self.model.refresh_row(ui_item["index"])
        self._actualizar_reportes()
        if getattr(self, "vinyl_ui", None) is not None:
            self.vinyl_ui.refresh()

    def _actualizar_reportes(self):
        failed_items = [
            (self.songs[item["index"]], item)
            for item in self.items_ui
            if item["state"] == "error"
        ]
        self.reportes_page.set_failures(failed_items)

    def _subir_fallidas_al_inicio(self):
        entradas = list(zip(self.songs, self.items_ui))
        entradas.sort(key=lambda entrada: entrada[1]["state"] != "error")
        self.songs = [song for song, _ in entradas]
        self.items_ui = [item for _, item in entradas]
        for index, item in enumerate(self.items_ui):
            item["index"] = index
        self.model.set_records(self.songs, self.items_ui)
        if getattr(self, "vinyl_ui", None) is not None:
            self.vinyl_ui.set_songs(self.songs, self.items_ui)

    def _descarga_terminada(self, exitos, fallos, detenida=False):
        self.descargando = False
        self.pausado = False
        self.progreso_actual = 0
        self.progreso_total = 0
        self._progress_timer.stop()
        self.btn_descargar.setEnabled(True)
        self.btn_buscar.setEnabled(True)
        self.btn_limpiar.setEnabled(True)
        self.btn_pausar.setEnabled(False)
        self.btn_pausar.setText(tr("btn_pausar"))
        self.btn_detener.setEnabled(False)
        self.btn_detener.setText(tr("btn_detener"))
        self._stop_download_event.clear()
        self.scrollbar.setEnabled(True)
        if fallos:
            self._subir_fallidas_al_inicio()
            self.list_view.scrollToTop()
        self.guardar_busqueda()
        if getattr(self, "vinyl_ui", None) is not None:
            self.vinyl_ui.refresh()

        estado = (
            tr("estado_descarga_detenida")
            if detenida
            else tr("estado_proceso_finalizado")
        )
        self.actualizar_estado(
            estado,
            tr("estado_resultado_descarga", exitos=exitos, fallos=fallos),
        )
        self.actualizar_tooltip()
        if detenida:
            return
        if fallos:
            self.enviar_notificacion(
                tr("notif_descarga_titulo"),
                tr(
                    "notif_descarga_con_errores",
                    exitos=exitos,
                    fallos=fallos,
                ),
            )
        else:
            self.enviar_notificacion(
                tr("notif_descarga_titulo"),
                tr("notif_descarga_ok", exitos=exitos),
            )

    def closeEvent(self, event):
        if self._force_exit:
            event.accept()
            return
        self.ocultar_ventana()
        event.ignore()