"""Acciones POO del menú contextual universal de canciones."""

import os
import subprocess
import sys
import threading
from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from Conf_idioma.idioma_manager import obtener_idioma
from meisplayer.integrations.youtube_auth import youtube_auth_service
from meisplayer.library.playlist_service import FAVORITES_PLAYLIST_ID
from meisplayer.library.tags import TrackInfo
from meisplayer.ui.context_menu.models import (
    MenuAction,
    MenuContext,
    MenuGroup,
    MenuSource,
    MenuSubItem,
)
from meisplayer.ui.icons import theme_color
from meisplayer.ui.playlist_editor_dialog import PlaylistEditorDialog

_CTX_STRINGS = {
    "esp": {
        "play_now": "Reproducir ahora",
        "play_next": "Reproducir siguiente",
        "add_to_queue": "Agregar a la lista de reproducción",
        "add_fav": "Añadir a favoritos",
        "remove_fav": "Quitar de favoritos",
        "add_playlist": "Añadir a playlist",
        "new_playlist": "Nueva playlist...",
        "remove_queue": "Quitar de la cola",
        "remove_playlist": "Quitar de esta playlist",
        "download": "Descargar",
        "already_downloaded": "Ya descargada",
        "share": "Compartir",
        "view_album": "Ver álbum",
        "view_artist": "Ver artista",
        "start_radio": "Iniciar radio de la canción",
        "show_folder": "Mostrar en carpeta",
        "properties": "Propiedades de la canción",
        "remove_library": "Eliminar de la biblioteca",
        "redownload": "Volver a descargar",
        "remove_history": "Eliminar del historial",
        "toast_play_next": "Se reproducirá a continuación",
        "toast_added_queue": "Agregada a la cola",
        "toast_added_fav": "Agregada a favoritos",
        "toast_removed_fav": "Quitada de favoritos",
        "toast_link_copied": "Enlace copiado",
    },
    "eng": {
        "play_now": "Play now",
        "play_next": "Play next",
        "add_to_queue": "Add to queue",
        "add_fav": "Add to favorites",
        "remove_fav": "Remove from favorites",
        "add_playlist": "Add to playlist",
        "new_playlist": "New playlist...",
        "remove_queue": "Remove from queue",
        "remove_playlist": "Remove from this playlist",
        "download": "Download",
        "already_downloaded": "Already downloaded",
        "share": "Share",
        "view_album": "View album",
        "view_artist": "View artist",
        "start_radio": "Start song radio",
        "show_folder": "Show in folder",
        "properties": "Track properties",
        "remove_library": "Remove from library",
        "redownload": "Download again",
        "remove_history": "Remove from history",
        "toast_play_next": "Playing next",
        "toast_added_queue": "Added to queue",
        "toast_added_fav": "Added to favorites",
        "toast_removed_fav": "Removed from favorites",
        "toast_link_copied": "Link copied",
    },
    "prt": {
        "play_now": "Reproduzir agora",
        "play_next": "Reproduzir a seguir",
        "add_to_queue": "Adicionar à fila",
        "add_fav": "Adicionar aos favoritos",
        "remove_fav": "Remover dos favoritos",
        "add_playlist": "Adicionar à playlist",
        "new_playlist": "Nova playlist...",
        "remove_queue": "Remover da fila",
        "remove_playlist": "Remover desta playlist",
        "download": "Baixar",
        "already_downloaded": "Já baixada",
        "share": "Compartilhar",
        "view_album": "Ver álbum",
        "view_artist": "Ver artista",
        "start_radio": "Iniciar rádio da música",
        "show_folder": "Mostrar na pasta",
        "properties": "Propriedades da música",
        "remove_library": "Remover da biblioteca",
        "redownload": "Baixar novamente",
        "remove_history": "Remover do histórico",
        "toast_play_next": "Será reproduzida a seguir",
        "toast_added_queue": "Adicionada à fila",
        "toast_added_fav": "Adicionada aos favoritos",
        "toast_removed_fav": "Removida dos favoritos",
        "toast_link_copied": "Link copiado",
    },
    "itl": {
        "play_now": "Riproduci ora",
        "play_next": "Riproduci dopo",
        "add_to_queue": "Aggiungi alla coda",
        "add_fav": "Aggiungi ai preferiti",
        "remove_fav": "Rimuovi dai preferiti",
        "add_playlist": "Aggiungi alla playlist",
        "new_playlist": "Nuova playlist...",
        "remove_queue": "Rimuovi dalla coda",
        "remove_playlist": "Rimuovi da questa playlist",
        "download": "Scarica",
        "already_downloaded": "Già scaricata",
        "share": "Condividi",
        "view_album": "Mostra album",
        "view_artist": "Mostra artista",
        "start_radio": "Avvia radio del brano",
        "show_folder": "Mostra nella cartella",
        "properties": "Proprietà del brano",
        "remove_library": "Rimuovi dalla libreria",
        "redownload": "Scarica di nuovo",
        "remove_history": "Rimuovi dalla cronologia",
        "toast_play_next": "In riproduzione successiva",
        "toast_added_queue": "Aggiunta alla coda",
        "toast_added_fav": "Aggiunta ai preferiti",
        "toast_removed_fav": "Rimossa dai preferiti",
        "toast_link_copied": "Link copiato",
    },
}


def _ctx_t(key: str) -> str:
    table = _CTX_STRINGS.get(obtener_idioma(), _CTX_STRINGS["esp"])
    return table.get(key, _CTX_STRINGS["esp"].get(key, key))


def _fmt_duration(seconds: float) -> str:
    s = int(max(0, seconds or 0))
    return f"{s // 60}:{s % 60:02d}" if s > 0 else "-"


class TrackPropertiesDialog(QDialog):
    """Muestra las propiedades detalladas de una canción (local o streaming)."""

    def __init__(self, track: TrackInfo, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Propiedades de la canción")
        self.setMinimumWidth(440)

        fg = theme_color("foreground", "#ffffff")
        secondary = theme_color("secondary", "#b0a4bd")
        accent = theme_color("accent", "#e879b9")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        header = QLabel(track.title or "Sin título")
        header.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        header.setWordWrap(True)
        header.setStyleSheet(f"color: {accent}; background: transparent;")
        layout.addWidget(header)

        ext = (
            os.path.splitext(track.path)[1].lstrip(".").upper()
            if (track.is_local and track.path)
            else "Streaming (YouTube Music)"
        )
        location = (
            os.path.normpath(track.path)
            if (track.is_local and track.path)
            else (track.share_url or track.path or "-")
        )

        form = QFormLayout()
        form.setSpacing(8)
        rows = [
            ("Título:", track.title or "-"),
            ("Artista:", track.display_artist or "-"),
            ("Álbum:", track.album or "-"),
            ("Duración:", _fmt_duration(track.duration_s)),
            ("Formato:", ext or "-"),
            ("Origen:", "Archivo local" if track.is_local else "Streaming"),
            ("Ruta / URL:", location),
        ]
        if track.ytmusic_id:
            rows.append(("ID YouTube Music:", track.ytmusic_id))

        for k, v in rows:
            lbl_k = QLabel(k)
            lbl_k.setStyleSheet(f"color: {secondary}; font-weight: 600; background: transparent;")
            lbl_v = QLabel(v)
            lbl_v.setWordWrap(True)
            lbl_v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            lbl_v.setStyleSheet(f"color: {fg}; background: transparent;")
            form.addRow(lbl_k, lbl_v)

        layout.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_close = QPushButton("Cerrar")
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_close)
        layout.addLayout(btn_row)


# ============================================================================
# GRUPO 1: REPRODUCCIÓN
# ============================================================================


class PlayNowAction(MenuAction):
    action_id = "play_now"
    group = MenuGroup.PLAYBACK
    order = 10

    def is_visible(self, ctx: MenuContext) -> bool:
        if ctx.source in (MenuSource.NOW_PLAYING, MenuSource.MINI_PLAYER):
            return False
        if ctx.source == MenuSource.DOWNLOAD_HISTORY and not ctx.is_downloaded and not ctx.track.ytmusic_id:
            return False
        return True

    def get_label(self, ctx: MenuContext) -> str:
        return _ctx_t("play_now")

    def get_icon(self, ctx: MenuContext) -> str:
        return "play"

    def execute(self, ctx: MenuContext) -> None:
        page = ctx.player_page
        if page is None:
            return
        if ctx.source == MenuSource.QUEUE and ctx.queue_index is not None:
            page._play_upcoming_row(ctx.queue_index)
            return
        if ctx.row_tracks and 0 <= ctx.row_index < len(ctx.row_tracks):
            page.queue.set_items(ctx.row_tracks, start=ctx.row_index)
            page._play_current(autoplay=True)
            return
        page.queue.set_items([ctx.track], start=0)
        page._play_current(autoplay=True)


class PlayNextAction(MenuAction):
    action_id = "play_next"
    group = MenuGroup.PLAYBACK
    order = 20

    def is_visible(self, ctx: MenuContext) -> bool:
        if ctx.source in (MenuSource.NOW_PLAYING, MenuSource.MINI_PLAYER):
            return False
        if ctx.source == MenuSource.DOWNLOAD_HISTORY and not ctx.is_downloaded and not ctx.track.ytmusic_id:
            return False
        return True

    def get_label(self, ctx: MenuContext) -> str:
        return _ctx_t("play_next")

    def get_icon(self, ctx: MenuContext) -> str:
        return "next"

    def execute(self, ctx: MenuContext) -> None:
        page = ctx.player_page
        if page is None:
            return
        if hasattr(page.queue, "insert_next"):
            page.queue.insert_next(ctx.track)
        else:
            page.queue.append(ctx.track)
        page._refresh_queue_view()
        ctx.toast("Se reproducirá a continuación")


class AddToQueueAction(MenuAction):
    action_id = "add_to_queue"
    group = MenuGroup.PLAYBACK
    order = 30

    def is_visible(self, ctx: MenuContext) -> bool:
        if ctx.source in (MenuSource.QUEUE, MenuSource.NOW_PLAYING, MenuSource.MINI_PLAYER):
            return False
        if ctx.source == MenuSource.DOWNLOAD_HISTORY and not ctx.is_downloaded and not ctx.track.ytmusic_id:
            return False
        return True

    def get_label(self, ctx: MenuContext) -> str:
        return _ctx_t("add_to_queue")

    def get_icon(self, ctx: MenuContext) -> str:
        return "queue"

    def execute(self, ctx: MenuContext) -> None:
        page = ctx.player_page
        if page is None:
            return
        page.queue.append(ctx.track)
        page._refresh_queue_view()
        ctx.toast("Agregada a la cola")


# ============================================================================
# GRUPO 2: COLECCIÓN
# ============================================================================


class ToggleFavoriteAction(MenuAction):
    action_id = "toggle_favorite"
    group = MenuGroup.COLLECTION
    order = 10

    def is_visible(self, ctx: MenuContext) -> bool:
        return ctx.favorites_service is not None

    def get_label(self, ctx: MenuContext) -> str:
        in_fav = ctx.favorites_service.contiene(ctx.track)
        return _ctx_t("remove_fav") if in_fav else _ctx_t("add_fav")

    def get_icon(self, ctx: MenuContext) -> str:
        in_fav = ctx.favorites_service.contiene(ctx.track)
        return "heart_filled" if in_fav else "heart"

    def execute(self, ctx: MenuContext) -> None:
        added = ctx.favorites_service.alternar(ctx.track)
        if ctx.player_page is not None:
            ctx.player_page._refresh_control_icons()
        ctx.toast("Agregada a favoritos" if added else "Quitada de favoritos")


class AddToPlaylistAction(MenuAction):
    action_id = "add_to_playlist"
    group = MenuGroup.COLLECTION
    order = 20

    def is_visible(self, ctx: MenuContext) -> bool:
        return ctx.playlist_service is not None

    def get_label(self, ctx: MenuContext) -> str:
        return _ctx_t("add_playlist")

    def get_icon(self, ctx: MenuContext) -> str:
        return "plus"

    def get_submenu(self, ctx: MenuContext) -> Optional[List[MenuSubItem]]:
        items: List[MenuSubItem] = []
        for pl in ctx.playlist_service.listar_usuario():
            already = ctx.playlist_service.contiene(pl.playlist_id, ctx.track)

            def _add(pid=pl.playlist_id, pname=pl.name):
                ok = ctx.playlist_service.agregar(pid, ctx.track)
                ctx.toast(
                    f"Agregada a '{pname}'" if ok else f"Ya está en '{pname}'"
                )

            items.append(
                MenuSubItem(
                    label=pl.name,
                    icon_name="check" if already else "music",
                    enabled=not already,
                    callback=_add,
                )
            )

        if items:
            items.append(MenuSubItem(label="", is_separator=True))

        def _create_and_add():
            dialog = PlaylistEditorDialog(parent=ctx.main_window)
            if dialog.exec() == dialog.DialogCode.Accepted:
                try:
                    pl = ctx.playlist_service.crear(
                        dialog.playlist_name,
                        cover_image_path=dialog.selected_cover_path,
                    )
                    ctx.playlist_service.agregar(pl.playlist_id, ctx.track)
                    ctx.toast(f"Creada '{pl.name}' y canción agregada")
                except Exception as error:
                    QMessageBox.warning(ctx.main_window, "Error", str(error))

        items.append(
            MenuSubItem(
                label=_ctx_t("new_playlist"),
                icon_name="plus",
                enabled=True,
                callback=_create_and_add,
            )
        )
        return items


class RemoveFromContainerAction(MenuAction):
    action_id = "remove_from_container"
    group = MenuGroup.COLLECTION
    order = 30

    def is_visible(self, ctx: MenuContext) -> bool:
        if ctx.source in (MenuSource.PLAYLIST, MenuSource.FAVORITES):
            return bool(ctx.playlist_id)
        if ctx.source == MenuSource.QUEUE:
            return True
        return False

    def get_label(self, ctx: MenuContext) -> str:
        if ctx.source == MenuSource.QUEUE:
            return _ctx_t("remove_queue")
        if ctx.source == MenuSource.FAVORITES or ctx.playlist_id == FAVORITES_PLAYLIST_ID:
            return _ctx_t("remove_fav")
        return _ctx_t("remove_playlist")

    def get_icon(self, ctx: MenuContext) -> str:
        return "close"

    def execute(self, ctx: MenuContext) -> None:
        if ctx.source == MenuSource.QUEUE and ctx.player_page is not None:
            queue = ctx.player_page.queue
            for i, item in enumerate(queue.items):
                if item.track_id == ctx.track.track_id:
                    queue.remove_at(i)
                    break
            ctx.player_page._refresh_queue_view()
            ctx.toast("Quitada de la cola")
            return

        if ctx.playlist_id and ctx.playlist_service is not None:
            ctx.playlist_service.quitar(ctx.playlist_id, ctx.track)
            if ctx.playlist_id == FAVORITES_PLAYLIST_ID:
                ctx.toast("Quitada de favoritos")
            else:
                ctx.toast("Quitada de la playlist")


# ============================================================================
# GRUPO 3: ACCIONES
# ============================================================================


class DownloadTrackAction(MenuAction):
    action_id = "download_track"
    group = MenuGroup.ACTIONS
    order = 10

    def is_visible(self, ctx: MenuContext) -> bool:
        if ctx.source == MenuSource.DOWNLOAD_HISTORY:
            return False
        if ctx.is_downloaded:
            return True
        return bool(ctx.track.is_streaming or ctx.track.ytmusic_id or ctx.raw_item)

    def is_enabled(self, ctx: MenuContext) -> bool:
        return not ctx.is_downloaded

    def get_label(self, ctx: MenuContext) -> str:
        return _ctx_t("already_downloaded") if ctx.is_downloaded else _ctx_t("download")

    def get_icon(self, ctx: MenuContext) -> str:
        return "check" if ctx.is_downloaded else "download"

    def execute(self, ctx: MenuContext) -> None:
        if ctx.is_downloaded or ctx.main_window is None:
            return
        song_dict = dict(ctx.raw_item) if ctx.raw_item else {
            "name": ctx.track.title,
            "artist": ctx.track.display_artist or "Desconocido",
            "album": ctx.track.album or "YouTube Music",
            "url": ctx.track.share_url or ctx.track.path,
            "cover_url": ctx.track.cover_url,
            "ytmusic_id": ctx.track.ytmusic_id,
            "duration_ms": int((ctx.track.duration_s or 0) * 1000),
            "origin": "web_search" if ctx.source == MenuSource.WEB_SEARCH else "url",
        }
        ctx.main_window.descargar_resultado_web(song_dict)


class ShareTrackAction(MenuAction):
    action_id = "share_track"
    group = MenuGroup.ACTIONS
    order = 20

    def is_visible(self, ctx: MenuContext) -> bool:
        return bool(ctx.track.ytmusic_id)

    def get_label(self, ctx: MenuContext) -> str:
        return _ctx_t("share")

    def get_icon(self, ctx: MenuContext) -> str:
        return "link"

    def execute(self, ctx: MenuContext) -> None:
        url = ctx.track.share_url
        if not url:
            return
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(url)
        ctx.toast("Enlace copiado")


# ============================================================================
# GRUPO 4: INFORMACIÓN Y GESTIÓN
# ============================================================================


class ViewAlbumAction(MenuAction):
    action_id = "view_album"
    group = MenuGroup.INFO
    order = 10

    def is_visible(self, ctx: MenuContext) -> bool:
        return bool(
            ctx.player_page is not None
            and ctx.track.album
            and ctx.track.album.strip().casefold() not in ("", "desconocido", "youtube", "youtube music")
            and ctx.player_page.has_album(ctx.track.album)
        )

    def get_label(self, ctx: MenuContext) -> str:
        return _ctx_t("view_album")

    def get_icon(self, ctx: MenuContext) -> str:
        return "disc"

    def execute(self, ctx: MenuContext) -> None:
        if ctx.player_page is not None:
            ctx.player_page.open_album_by_name(ctx.track.album)
            if ctx.main_window is not None:
                ctx.main_window._select_page_widget(ctx.player_page)


class ViewArtistAction(MenuAction):
    action_id = "view_artist"
    group = MenuGroup.INFO
    order = 20

    def is_visible(self, ctx: MenuContext) -> bool:
        artist = ctx.track.display_artist
        return bool(
            ctx.player_page is not None
            and artist
            and artist.strip().casefold() not in ("", "desconocido")
            and ctx.player_page.has_artist(artist)
        )

    def get_label(self, ctx: MenuContext) -> str:
        return _ctx_t("view_artist")

    def get_icon(self, ctx: MenuContext) -> str:
        return "user"

    def execute(self, ctx: MenuContext) -> None:
        if ctx.player_page is not None:
            ctx.player_page.open_artist_by_name(ctx.track.display_artist)
            if ctx.main_window is not None:
                ctx.main_window._select_page_widget(ctx.player_page)


class StartRadioAction(MenuAction):
    action_id = "start_radio"
    group = MenuGroup.INFO
    order = 30

    def is_visible(self, ctx: MenuContext) -> bool:
        return bool(ctx.track.ytmusic_id and ctx.player_page is not None)

    def get_label(self, ctx: MenuContext) -> str:
        return _ctx_t("start_radio")

    def get_icon(self, ctx: MenuContext) -> str:
        return "radio"

    def execute(self, ctx: MenuContext) -> None:
        video_id = ctx.track.ytmusic_id
        page = ctx.player_page
        win = ctx.main_window
        if not video_id or page is None:
            return
        ctx.toast("Generando radio de la canción...")

        def _worker():
            try:
                client = youtube_auth_service.create_ytmusic_client()
                watch = client.get_watch_playlist(videoId=video_id, radio=True, limit=25) or {}
                raw_tracks = watch.get("tracks") or []
                radio_tracks: List[TrackInfo] = []
                for item in raw_tracks:
                    vid = item.get("videoId")
                    if not vid:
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
                    cov = thumbs[-1].get("url", "") if thumbs else ""
                    radio_tracks.append(
                        TrackInfo(
                            path=f"https://music.youtube.com/watch?v={vid}",
                            title=item.get("title") or "Sin título",
                            artist=art_str,
                            album=alb_name,
                            source_type="streaming",
                            ytmusic_id=vid,
                            cover_url=cov,
                        )
                    )
                if not radio_tracks:
                    radio_tracks = [ctx.track]

                def _apply():
                    page.queue.set_items(radio_tracks, start=0)
                    page._play_current(autoplay=True)
                    if win is not None:
                        win._select_page_widget(page)
                    ctx.toast(f"Radio iniciada ({len(radio_tracks)} canciones)")

                if win is not None and hasattr(win, "_dispatcher"):
                    win._dispatcher.post(_apply)
            except Exception as error:
                if win is not None and hasattr(win, "_dispatcher"):
                    win._dispatcher.post(ctx.toast, f"No se pudo iniciar la radio: {error}")

        threading.Thread(target=_worker, name="song-radio-loader", daemon=True).start()


class ShowInFolderAction(MenuAction):
    action_id = "show_in_folder"
    group = MenuGroup.INFO
    order = 40

    def is_visible(self, ctx: MenuContext) -> bool:
        return bool(ctx.track.is_local and ctx.track.path and os.path.isfile(ctx.track.path))

    def get_label(self, ctx: MenuContext) -> str:
        return _ctx_t("show_folder")

    def get_icon(self, ctx: MenuContext) -> str:
        return "folder"

    def execute(self, ctx: MenuContext) -> None:
        path = ctx.track.path
        if not path or not os.path.isfile(path):
            ctx.toast("Archivo no encontrado en disco")
            return
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])


class SongPropertiesAction(MenuAction):
    action_id = "song_properties"
    group = MenuGroup.INFO
    order = 50

    def is_visible(self, ctx: MenuContext) -> bool:
        return True

    def get_label(self, ctx: MenuContext) -> str:
        return _ctx_t("properties")

    def get_icon(self, ctx: MenuContext) -> str:
        return "info"

    def execute(self, ctx: MenuContext) -> None:
        dialog = TrackPropertiesDialog(ctx.track, parent=ctx.main_window)
        dialog.exec()


class RemoveFromLibraryAction(MenuAction):
    action_id = "remove_from_library"
    group = MenuGroup.INFO
    order = 60

    def is_visible(self, ctx: MenuContext) -> bool:
        return bool(
            ctx.track.is_local
            and ctx.track.path
            and ctx.player_page is not None
            and ctx.source in (
                MenuSource.LIBRARY,
                MenuSource.ALBUM,
                MenuSource.ARTIST,
                MenuSource.PLAYLIST,
                MenuSource.FAVORITES,
                MenuSource.NOW_PLAYING,
            )
            and ctx.player_page.is_in_library(ctx.track.path)
        )

    def get_label(self, ctx: MenuContext) -> str:
        return _ctx_t("remove_library")

    def get_icon(self, ctx: MenuContext) -> str:
        return "trash"

    def execute(self, ctx: MenuContext) -> None:
        ans = QMessageBox.question(
            ctx.main_window,
            "Eliminar de la biblioteca",
            f"¿Quitar '{ctx.track.title}' de la biblioteca de MeisPlayer?\n"
            "(El archivo de audio en tu disco no se borrará.)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        ctx.player_page.remove_track_from_library(ctx.track.path)
        ctx.toast("Eliminada de la biblioteca")


# ============================================================================
# GRUPO 5: HISTORIAL DE DESCARGAS
# ============================================================================


class RedownloadHistoryAction(MenuAction):
    action_id = "history_redownload"
    group = MenuGroup.HISTORY
    order = 10

    def is_visible(self, ctx: MenuContext) -> bool:
        return bool(
            ctx.source == MenuSource.DOWNLOAD_HISTORY
            and ctx.history_entry is not None
            and getattr(ctx.history_entry, "source_url", "")
        )

    def get_label(self, ctx: MenuContext) -> str:
        return _ctx_t("redownload")

    def get_icon(self, ctx: MenuContext) -> str:
        return "refresh"

    def execute(self, ctx: MenuContext) -> None:
        if ctx.main_window is not None and ctx.history_entry is not None:
            ctx.main_window.redescargar_desde_historial(ctx.history_entry)


class RemoveFromHistoryAction(MenuAction):
    action_id = "history_remove"
    group = MenuGroup.HISTORY
    order = 20

    def is_visible(self, ctx: MenuContext) -> bool:
        return bool(
            ctx.source == MenuSource.DOWNLOAD_HISTORY
            and ctx.history_entry is not None
        )

    def get_label(self, ctx: MenuContext) -> str:
        return _ctx_t("remove_history")

    def get_icon(self, ctx: MenuContext) -> str:
        return "close"

    def execute(self, ctx: MenuContext) -> None:
        if ctx.main_window is not None and ctx.history_entry is not None:
            ctx.main_window.download_history_service.remove_entry(
                ctx.history_entry.entry_id
            )
            ctx.toast("Eliminada del historial")


def create_default_actions() -> List[MenuAction]:
    """Devuelve el conjunto estándar de acciones registradas en el menú."""
    return [
        PlayNowAction(),
        PlayNextAction(),
        AddToQueueAction(),
        ToggleFavoriteAction(),
        AddToPlaylistAction(),
        RemoveFromContainerAction(),
        DownloadTrackAction(),
        ShareTrackAction(),
        ViewAlbumAction(),
        ViewArtistAction(),
        StartRadioAction(),
        ShowInFolderAction(),
        SongPropertiesAction(),
        RemoveFromLibraryAction(),
        RedownloadHistoryAction(),
        RemoveFromHistoryAction(),
    ]