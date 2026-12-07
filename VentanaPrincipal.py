#VentanaPrincipal.py
import json
import os
import subprocess
import sys
import threading
import time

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
from ui.historial import HistorialStore
from ui.styles import (
    THEME_DARK,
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
        if theme_manager.current_theme.layout == "vinyl":
            self.setWindowFlags(
                Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
            )
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.resize(1054, 658)
            self.setMinimumSize(900, 560)
        else:
            self.resize(1040, 740)
            self.setMinimumSize(900, 640)
        self._centrado_inicial = False
        self._theme = dict(THEME_DARK)
        self._force_exit = False
        self.icon_path = resource_path(os.path.join("recursos", "imagenes", "Mei.ico"))
        if os.path.exists(self.icon_path):
            self.setWindowIcon(QIcon(self.icon_path))

        self._dispatcher = UiDispatcher(self)
        self.downloader_sp = MusicDownloader()
        self.downloader_yt = MusicDownloaderYT()
        self._cover_lookup_semaphore = threading.Semaphore(2)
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
        self.historial_store = HistorialStore(
            os.path.join(base_path, "historial.json")
        )
        self._ultima_url_buscada = ""

        self._create_widgets()
        self._create_tray_icon()
        self._progress_timer = QTimer(self)
        self._progress_timer.setInterval(100)
        self._progress_timer.timeout.connect(self.list_view.viewport().update)
        if getattr(self, "vinyl_ui", None) is not None:
            self._progress_timer.timeout.connect(self.vinyl_ui.refresh)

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
        self.page_stack.setCurrentIndex(page_index)
        self.nav_buttons[page_index].setChecked(True)

    def cambiar_idioma(self, codigo):
        from Conf_idioma.idioma_manager import guardar_idioma, obtener_idioma
        from PySide6.QtWidgets import QMessageBox
        import subprocess
        import sys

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
            subprocess.Popen(command, cwd=working_directory)
            self.salir_programa()
        except Exception as error:
            QMessageBox.critical(self, tr("config_error_titulo"), str(error))

    def seleccionar_tema(self, theme_id):
        if theme_manager.current_theme_id == theme_id:
            theme_name = theme_manager.get_theme(theme_id).name
            QMessageBox.information(
                self,
                tr("msg_tema_seleccionado_titulo"),
                tr("msg_tema_seleccionado", nombre=theme_name),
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

        current_theme = theme_manager.current_theme_id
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
            theme_manager.select_theme(theme_id)
            subprocess.Popen(command, cwd=working_directory)
        except (OSError, ValueError) as error:
            restore_error = None
            try:
                theme_manager.select_theme(current_theme)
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

    def showEvent(self, event):
        super().showEvent(event)
        if not self._centrado_inicial:
            self._centrado_inicial = True
            QTimer.singleShot(0, self._centrar_en_pantalla)

    def _centrar_en_pantalla(self):
        screen = self.screen() or QApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        frame_geometry = self.frameGeometry()
        frame_geometry.moveCenter(available.center())
        self.move(frame_geometry.topLeft())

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

    def _request_cover(self, index, url):
        if not url:
            if index >= len(self.songs):
                return
            threading.Thread(
                target=self._lookup_preview_cover,
                args=(
                    index,
                    dict(self.songs[index]),
                    self.downloader_sp,
                ),
                daemon=True,
            ).start()
            return

        def loaded(path):
            self._dispatcher.post(self._apply_cover, index, url, path)

        descargar_caratula(url, loaded)

    def _preparar_portadas_sin_api(self, canciones, downloader):
        total = len(canciones)
        for index, song in enumerate(canciones, start=1):
            self._marcar_fuente_publica(song)
            if not song.get("cover_url"):
                try:
                    metadata = downloader.obtener_metadatos_preview(song)
                    if metadata:
                        song.update(metadata)
                except Exception as error:
                    print(
                        f"No se pudo preparar la portada de "
                        f"'{song.get('name', 'canción')}': {error}"
                    )
            self._dispatcher.post(
                self.actualizar_estado,
                tr(
                    "estado_buscando_portadas",
                    actual=index,
                    total=total,
                ),
                "",
            )

        pending = {}
        for song in canciones:
            cover_url = song.get("cover_url")
            if not cover_url or cover_url in pending:
                continue

            completed = threading.Event()
            result = {}

            def on_cover_loaded(path, event=completed, outcome=result):
                outcome["path"] = path
                event.set()

            pending[cover_url] = (completed, result)
            descargar_caratula(cover_url, on_cover_loaded)

        cached_covers = {}
        for index, (cover_url, (completed, result)) in enumerate(
            pending.items(),
            start=1,
        ):
            completed.wait()
            path = result.get("path")
            if path:
                cached_covers[cover_url] = path
            self._dispatcher.post(
                self.actualizar_estado,
                tr(
                    "estado_cargando_portadas",
                    actual=index,
                    total=len(pending),
                ),
                "",
            )
        return cached_covers

    def _preparar_cache_sin_api(self, canciones, downloader):
        try:
            cached_covers = self._preparar_portadas_sin_api(
                canciones,
                downloader,
            )
        except Exception as error:
            self._dispatcher.post(self._cache_sin_api_fallida, error)
            return
        self._dispatcher.post(
            self._mostrar_cache_sin_api,
            canciones,
            cached_covers,
        )

    def _mostrar_cache_sin_api(self, canciones, cached_covers):
        self.songs = canciones
        self.actualizar_lista_visual(canciones, cached_covers)
        self.actualizar_estado(
            tr("estado_cache_cargada", n=len(canciones))
        )
        self.btn_buscar.setEnabled(True)
        self.btn_limpiar.setEnabled(True)

    def _cache_sin_api_fallida(self, error):
        self.actualizar_estado(
            tr("estado_cache_error", error=error)
        )
        self.btn_buscar.setEnabled(True)
        self.btn_limpiar.setEnabled(True)

    def _lookup_preview_cover(self, index, song_snapshot, downloader):
        try:
            with self._cover_lookup_semaphore:
                metadata = downloader.obtener_metadatos_preview(song_snapshot)
        except Exception as error:
            print(
                f"No se pudo buscar la portada de "
                f"'{song_snapshot.get('name', 'canción')}' en YouTube Music: {error}"
            )
            return

        if metadata and metadata.get("cover_url"):
            self._dispatcher.post(
                self._apply_preview_metadata,
                index,
                song_snapshot,
                metadata,
            )

    def _apply_preview_metadata(self, index, song_snapshot, metadata):
        if index >= len(self.songs):
            return
        song = self.songs[index]
        if any(
            song.get(key) != song_snapshot.get(key)
            for key in ("name", "artist", "url", "duration_ms")
        ):
            return

        song.update(metadata)
        self.model.refresh_row(index)
        self._request_cover(index, song["cover_url"])

    def _apply_cover(self, index, url, path):
        if path is None or index >= len(self.songs):
            return
        if self.songs[index].get("cover_url") != url:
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
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def salir_programa(self):
        self._force_exit = True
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

    def cargar_ultima_busqueda(self):
        if os.path.exists(self.ruta_cache):
            try:
                with open(self.ruta_cache, "r", encoding="utf-8") as cache_file:
                    songs = json.load(cache_file)
                if self.downloader_sp.mode == MODO_SIN_API:
                    self.btn_buscar.setEnabled(False)
                    self.btn_limpiar.setEnabled(False)
                    self.actualizar_estado(
                        tr("estado_preparando_portadas")
                    )
                    threading.Thread(
                        target=self._preparar_cache_sin_api,
                        args=(songs, self.downloader_sp),
                        daemon=True,
                    ).start()
                    return

                self.songs = songs
                self.actualizar_lista_visual(self.songs)
                self.actualizar_estado(
                    tr("estado_cache_cargada", n=len(self.songs))
                )
            except (OSError, ValueError) as error:
                self.actualizar_estado(
                    tr("estado_cache_lectura_error", error=error)
                )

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
                    raise ValueError(
                        "El archivo de configuración no es válido."
                    )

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
            cached_covers = None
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
                    cached_covers = self._preparar_portadas_sin_api(
                        canciones,
                        self.downloader_sp,
                    )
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
                cached_covers,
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
            cached_covers = self._preparar_portadas_sin_api(
                canciones,
                self.downloader_sp,
            )
            self._dispatcher.post(
                self._actualizar_lista_y_visual,
                canciones,
                True,
                cached_covers,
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
                song["cover_url"] = None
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
        cached_covers=None,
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
        if desde_scraping:
            self._aplicar_portadas_precargadas(
                nuevas_canciones,
                nuevas_items,
                cached_covers or {},
            )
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
        self._registrar_historial(self._ultima_url_buscada, nuevas_canciones)
        self.url_entry.clear()

    def _aplicar_portadas_precargadas(self, canciones, items, cached_covers):
        cover_size = (
            QSize(260, 260)
            if theme_manager.current_theme.layout == "vinyl"
            else QSize(48, 48)
        )
        for song, item in zip(canciones, items):
            item["cover_requested"] = True
            path = cached_covers.get(song.get("cover_url"))
            if not path:
                continue
            pixmap = cargar_pixmap(path, cover_size)
            if not pixmap.isNull():
                item["cover_pixmap"] = pixmap

    def actualizar_lista_visual(self, canciones, cached_covers=None):
        self.items_ui = [
            self._crear_modelo_item(index)
            for index in range(len(canciones))
        ]
        if cached_covers is not None:
            self._aplicar_portadas_precargadas(
                canciones,
                self.items_ui,
                cached_covers,
            )
        self.model.set_records(self.songs, self.items_ui)
        if getattr(self, "vinyl_ui", None) is not None:
            self.vinyl_ui.set_songs(self.songs, self.items_ui)
        self._actualizar_contador_canciones()
        self._actualizar_reportes()
        self.list_view.scrollToTop()

    # ------------------------------------------------------------ historial
    def _refrescar_historial(self):
        page = getattr(self, "historial_page", None)
        if page is not None:
            page.set_items(self.historial_store.items)

    def _registrar_historial(self, url, canciones):
        if not url or not canciones:
            return
        threading.Thread(
            target=self._resolver_historial_en_hilo,
            args=(url, list(canciones)),
            daemon=True,
        ).start()

    def _resolver_historial_en_hilo(self, url, canciones):
        try:
            item = self._crear_item_historial(url, canciones)
        except Exception as error:
            print(f"No se pudo registrar el historial: {error}")
            return
        self._dispatcher.post(self._agregar_historial, item)

    def _agregar_historial(self, item):
        self.historial_store.agregar(item)
        self._refrescar_historial()

    def _crear_item_historial(self, url, canciones):
        primera = canciones[0]
        es_youtube = "youtube.com" in url or "youtu.be" in url

        if es_youtube:
            tipo = "youtube"
            if len(canciones) == 1:
                nombre = primera.get("name")
            else:
                nombre = tr("historial_playlist_yt")
            portada = primera.get("cover_url")
        else:
            tipo, nombre, portada = self._info_spotify_historial(
                url,
                primera,
            )
            portada = portada or primera.get("cover_url")

        return {
            "tipo": tipo,
            "url": url,
            "nombre": nombre or tr("historial_playlist_spotify"),
            "portada": portada,
            "n_canciones": len(canciones),
        }

    def _info_spotify_historial(self, url, primera):
        scraper = self.downloader_sp.scraper_sin_api
        tipo, recurso_id = scraper.spotify_resource_from_url(url)
        tipo = tipo or "playlist"
        nombre, portada = None, None

        # 1) oEmbed público (si tu ScrapingSinApi lo tiene, como en Android)
        if recurso_id:
            oembed = getattr(scraper, "_oembed", None)
            if callable(oembed):
                try:
                    datos = oembed(
                        f"https://open.spotify.com/{tipo}/{recurso_id}"
                    ) or {}
                    nombre = datos.get("title")
                    portada = datos.get("thumbnail_url")
                except Exception as error:
                    print(f"oEmbed falló: {error}")

        # 2) API de Spotify (modo API)
        sp = getattr(self.downloader_sp, "sp", None)
        if not nombre and sp is not None and recurso_id:
            try:
                info = None
                if tipo == "playlist":
                    info = sp.playlist(recurso_id, fields="name,images")
                elif tipo == "album":
                    info = sp.album(recurso_id)
                if info:
                    nombre = info.get("name")
                    imagenes = info.get("images") or []
                    if imagenes and not portada:
                        portada = imagenes[0].get("url")
            except Exception as error:
                print(f"No se pudo leer el nombre desde la API: {error}")

        # 3) Respaldo con lo que ya se tiene
        if not nombre:
            if tipo == "track":
                nombre = primera.get("name")
            elif tipo == "album" and primera.get("album") not in (None, "Desconocido"):
                nombre = primera["album"]
            else:
                nombre = tr(f"historial_{tipo}_spotify")
        return tipo, nombre, portada

    def abrir_desde_historial(self, url):
        self._select_page(0)
        self.url_entry.setText(url)
        if self.btn_buscar.isEnabled():
            self.iniciar_busqueda()

    def eliminar_de_historial(self, url):
        self.historial_store.eliminar(url)
        self._refrescar_historial()

    def vaciar_historial(self):
        if not self.historial_store.items:
            return
        respuesta = QMessageBox.question(
            self,
            tr("historial_borrar_titulo"),
            tr("historial_borrar_pregunta"),
        )
        if respuesta != QMessageBox.StandardButton.Yes:
            return
        self.historial_store.vaciar()
        self._refrescar_historial()

    # ------------------------------------------------------------ descarga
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

            downloader = (
                self.downloader_yt
                if "youtube.com" in cancion["url"] or "youtu.be" in cancion["url"]
                else self.downloader_sp
            )
            try:
                path = downloader.download_song(
                    cancion,
                    formato,
                    carpeta_destino,
                )
            except Exception as error:
                print(f"Error al descargar '{cancion['name']}': {error}")
                path = None
                error_reason = str(error)
            else:
                error_reason = (
                    getattr(downloader, "last_error", None)
                    or tr("estado_error_item")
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
        self.btn_detener.setText(tr("btn_deteniendo"))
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
