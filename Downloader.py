#Downloader.py
import spotipy
import os
import re
import sys
import yt_dlp
import urllib.request
import syncedlyrics
import io
import subprocess
import time
import json
import asyncio
import xazam
import difflib
import threading
from PIL import Image
from spotipy.oauth2 import SpotifyOAuth
from ytmusicapi import YTMusic
from lyrics_utils import buscar_y_guardar_letra, guardar_letra
from ScrapingSinApi import ScrapingSinApi
from Conf_idioma.idioma_manager import tr

REDIRECT_URI = "http://127.0.0.1:8080/callback"
MODO_API = "api"
MODO_SIN_API = "scraping"
FORMATOS_SOPORTADOS = ("mp3", "m4a")
ARTISTA_DESCONOCIDO = "desconocido"
_SIN_CACHE = object()


def obtener_ruta_config():
    if getattr(sys, 'frozen', False):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, "config.json")


def obtener_modo_spotify():
    config_path = obtener_ruta_config()
    if not os.path.exists(config_path):
        return MODO_API

    with open(config_path, "r", encoding="utf-8") as config_file:
        config = json.load(config_file)
    if not isinstance(config, dict):
        raise ValueError("El archivo de configuración no es válido.")

    mode = config.get("SPOTIFY_MODE", MODO_API)
    if mode not in (MODO_API, MODO_SIN_API):
        raise ValueError("El modo de Spotify configurado no es válido.")
    return mode


def guardar_modo_spotify(mode):
    if mode not in (MODO_API, MODO_SIN_API):
        raise ValueError("El modo de Spotify indicado no es válido.")

    config_path = obtener_ruta_config()
    config = {}
    if os.path.exists(config_path):
        with open(config_path, "r", encoding="utf-8") as config_file:
            config = json.load(config_file)
        if not isinstance(config, dict):
            raise ValueError("El archivo de configuración no es válido.")

    config["SPOTIFY_MODE"] = mode
    with open(config_path, "w", encoding="utf-8") as config_file:
        json.dump(config, config_file, indent=4)


def obtener_ultima_carpeta():
    config_path = obtener_ruta_config()
    if os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                return config.get("ULTIMA_CARPETA", os.path.expanduser("~"))
        except:
            pass
    return os.path.expanduser("~")


def guardar_ultima_carpeta(ruta):
    config_path = obtener_ruta_config()
    config = {}
    if os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except:
            pass

    config["ULTIMA_CARPETA"] = ruta

    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=4)
    except Exception as e:
        print(f"No se pudo guardar la última carpeta: {e}")


def obtener_ultimo_formato():
    config_path = obtener_ruta_config()
    if os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                formato = config.get("ULTIMO_FORMATO", "mp3")
                return formato if formato in FORMATOS_SOPORTADOS else "mp3"
        except:
            pass
    return "mp3"


def guardar_ultimo_formato(formato):
    if formato not in FORMATOS_SOPORTADOS:
        raise ValueError("El formato de descarga seleccionado no es válido.")

    config_path = obtener_ruta_config()
    config = {}
    if os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except:
            pass

    config["ULTIMO_FORMATO"] = formato

    try:
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=4)
    except Exception as e:
        print(f"No se pudo guardar el último formato: {e}")


class MusicDownloader:
    def __init__(self, mode=None):
        config_path = obtener_ruta_config()

        if not os.path.exists(config_path):
            raise Exception("No se encontró el archivo de configuración.")

        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)

        self.mode = mode or obtener_modo_spotify()
        if self.mode not in (MODO_API, MODO_SIN_API):
            raise ValueError("El modo de Spotify indicado no es válido.")

        self.sp = None
        if self.mode == MODO_API:
            client_id = config.get("CLIENT_ID")
            client_secret = config.get("CLIENT_SECRET")
            if not client_id or not client_secret:
                raise ValueError(
                    "Configura las llaves de Spotify o selecciona el modo sin API."
                )
            self.sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
                client_id=client_id,
                client_secret=client_secret,
                redirect_uri=REDIRECT_URI,
                scope="playlist-read-private"
            ))
        self.scraper_sin_api = ScrapingSinApi()
        self.ytmusic = YTMusic()
        self._ytmusic_album_cache = {}
        self._ytmusic_result_cache = {}
        self._ytmusic_lock = threading.Lock()

    def _verificar_audio(self, ruta_audio, artista_esperado, titulo_esperado):
        """
        Devuelve (ok, query, artista): query = "artista titulo" según Shazam
        y artista = solo el artista según Shazam.
        """
        try:
            if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
                directorio_ffmpeg = sys._MEIPASS
            else:
                directorio_ffmpeg = os.path.abspath(".")

            ffmpeg_exe = os.path.join(directorio_ffmpeg, "ffmpeg.exe" if os.name == 'nt' else "ffmpeg")
            temp_fragmento = ruta_audio + "_muestra.tmp"

            comando = [
                ffmpeg_exe, '-y', '-ss', '30', '-i', ruta_audio, '-t', '20',
                '-acodec', 'libmp3lame', '-ar', '44100', '-ab', '128k',
                '-f', 'mp3', temp_fragmento
            ]

            subprocess.run(comando, check=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)

            if not os.path.exists(temp_fragmento):
                return False, None, None

            with open(temp_fragmento, "rb") as f:
                audio_bytes = f.read()

            async def _identificar():
                async with xazam.ShazamTransport() as transport:
                    client = xazam.ShazamClient(transport)
                    return await client.identify(audio_bytes)

            resultado = asyncio.run(_identificar())

            if os.path.exists(temp_fragmento):
                try: os.remove(temp_fragmento)
                except: pass

            if not resultado.matched:
                return False, None, None

            track = resultado.track
            return True, f"{track.subtitle} {track.title}", track.subtitle

        except Exception as e:
            print(f"Aviso: Error en la verificacion con Shazam: {e}")
            if 'temp_fragmento' in locals() and os.path.exists(temp_fragmento):
                try: os.remove(temp_fragmento)
                except: pass
            return False, None, None

    def search_songs(self, url):
        if self.mode == MODO_SIN_API:
            return self.scraper_sin_api.search_songs(url)
        if self.sp is None:
            raise RuntimeError("El cliente de Spotify API no está disponible.")

        resource_type, resource_id = (
            self.scraper_sin_api.spotify_resource_from_url(url)
        )

        if resource_type == "playlist":
            results = self.sp.playlist_items(resource_id)
            tracks = results["items"]

            while results["next"]:
                time.sleep(1.5)
                results = self.sp.next(results)
                tracks.extend(results["items"])

            return [
                song
                for item in tracks
                if (item.get("track") or item.get("item"))
                and (song := self._spotify_track_to_song(
                    item.get("track") or item.get("item")
                ))
            ]

        if resource_type == "album":
            album = self.sp.album(resource_id)
            results = self.sp.album_tracks(resource_id)
            tracks = results["items"]

            while results["next"]:
                time.sleep(1.5)
                results = self.sp.next(results)
                tracks.extend(results["items"])

            songs = []
            for track in tracks:
                track_with_album = dict(track)
                track_with_album["album"] = album
                song = self._spotify_track_to_song(track_with_album)
                if song:
                    songs.append(song)
            return songs

        if resource_type == "track":
            track = self.sp.track(resource_id)
            song = self._spotify_track_to_song(track) if track else None
            return [song] if song else []
        return []

    @staticmethod
    def _spotify_track_to_song(track):
        try:
            duration_ms = track.get("duration_ms", 0)
            duration_seconds = duration_ms // 1000
            minutes, seconds = divmod(duration_seconds, 60)
            album_info = track.get("album", {})
            images = album_info.get("images", [])
            release_date = album_info.get("release_date", "")
            return {
                "name": track.get("name", "Desconocido"),
                "artist": (
                    track["artists"][0]["name"]
                    if track.get("artists")
                    else "Desconocido"
                ),
                "url": track.get("external_urls", {}).get("spotify", ""),
                "album": album_info.get("name", "Desconocido"),
                "duration_ms": duration_ms,
                "duration_str": f"{minutes}:{seconds:02d}",
                "year": release_date[:4] if release_date else "Desconocido",
                "cover_url": images[0].get("url") if images else None,
            }
        except (KeyError, IndexError, TypeError, AttributeError):
            return None

    @staticmethod
    def _mejor_url_miniatura(thumbnails):
        miniaturas_validas = [
            thumbnail
            for thumbnail in thumbnails or []
            if isinstance(thumbnail, dict) and thumbnail.get("url")
        ]
        if not miniaturas_validas:
            return None
        mejor_miniatura = max(
            miniaturas_validas,
            key=lambda thumbnail: (
                thumbnail.get("width", 0) * thumbnail.get("height", 0)
            ),
        )
        return mejor_miniatura["url"]

    @staticmethod
    def _mejorar_url_yt(url, lado=544):
        """Las miniaturas de YT Music vienen en 60/120 px; permite pedir otro tamaño."""
        if not url:
            return url
        return re.sub(r"=w\d+-h\d+", f"=w{lado}-h{lado}", url, count=1)

    @staticmethod
    def _es_metadatos_publicos_sin_api(song_dict):
        source = song_dict.get("metadata_source") or ""
        url = song_dict.get("url", "")
        return source.startswith("spotify_public_") or (
            ("/playlist/" in url or "/album/" in url)
            and song_dict.get("album") == "Desconocido"
        )

    @staticmethod
    def _es_playlist_publica_sin_api(song_dict):
        return (
            song_dict.get("metadata_source") == "spotify_public_playlist"
            or (
                "/playlist/" in song_dict.get("url", "")
                and song_dict.get("album") == "Desconocido"
            )
        )

    @staticmethod
    def _artista_desconocido(song_dict):
        artista = (song_dict.get("artist") or "").strip().casefold()
        return not artista or artista == ARTISTA_DESCONOCIDO

    @staticmethod
    def _artista_desde_resultado(resultado):
        """Devuelve el nombre del primer artista de un resultado de YT Music."""
        if not resultado:
            return None
        artistas = resultado.get("artists") or []
        for artista in artistas:
            if isinstance(artista, dict) and artista.get("name"):
                return artista["name"]
        return None

    @staticmethod
    def _normalizar_titulo(texto):
        """Quita (feat. X), [Live], '- Remastered 2011', etc. para comparar títulos."""
        texto = (texto or "").casefold()
        texto = re.sub(r"\(.*?\)|\[.*?\]", " ", texto)
        texto = re.sub(r"\s-\s.*$", " ", texto)
        texto = re.sub(r"\b(feat|ft)\.?\s.*$", " ", texto)
        texto = re.sub(r"[^\w\s]", " ", texto)
        return " ".join(texto.split())

    def _resultado_es_confiable(self, song_dict, resultado):
        """
        Decide si un resultado de YouTube Music corresponde a la canción.
        Es más tolerante que una comparación literal de títulos.
        """
        if not resultado:
            return False

        a = self._normalizar_titulo(song_dict.get("name", ""))
        b = self._normalizar_titulo(resultado.get("title", ""))
        similitud = difflib.SequenceMatcher(None, a, b).ratio()

        if similitud >= 0.80:
            return True
        if len(a) >= 4 and len(b) >= 4 and (a in b or b in a):
            return True

        # Duración casi idéntica + títulos medianamente parecidos
        duracion = resultado.get("duration_seconds")
        objetivo = (song_dict.get("duration_ms") or 0) / 1000
        return bool(
            duracion is not None
            and objetivo
            and abs(duracion - objetivo) <= 3
            and similitud >= 0.5
        )

    def _completar_portada(self, song_dict):
        """Respaldo: portada oficial de Spotify (oEmbed) si aún no hay ninguna."""
        if song_dict.get("cover_url"):
            return
        track_url = song_dict.get("track_url")
        if not track_url:
            return
        cover = self.scraper_sin_api.portada_de_track(track_url)
        if cover:
            song_dict["cover_url"] = cover

    def _resolver_artista_desconocido(self, song_dict):
        """
        Si el artista es desconocido (modo sin API, canciones individuales),
        lo completa con el que devuelve YouTube Music. Solo se acepta si el
        título del resultado se parece lo suficiente al de la canción.
        """
        if not self._es_metadatos_publicos_sin_api(song_dict):
            return
        if not self._artista_desconocido(song_dict):
            return

        resultado = self._buscar_resultado_ytmusic(song_dict)
        if not resultado:
            return

        if not self._resultado_es_confiable(song_dict, resultado):
            return

        artista = self._artista_desde_resultado(resultado)
        if not artista:
            return

        song_dict["artist"] = artista
        # Reutiliza el resultado ya encontrado con la nueva clave (con artista)
        # para no repetir la búsqueda en YouTube Music.
        with self._ytmusic_lock:
            self._ytmusic_result_cache[self._ytmusic_cache_key(song_dict)] = resultado

    def _detalles_album(self, album_id):
        """Detalles del álbum en YT Music, con caché. La red va fuera del lock."""
        with self._ytmusic_lock:
            detalles = self._ytmusic_album_cache.get(album_id, _SIN_CACHE)
        if detalles is not _SIN_CACHE:
            return detalles
        try:
            detalles = self.ytmusic.get_album(album_id)
        except Exception as error:
            detalles = None
            print(
                f"Aviso: no se pudieron obtener los detalles del álbum "
                f"{album_id} de YouTube Music: {error}"
            )
        with self._ytmusic_lock:
            self._ytmusic_album_cache[album_id] = detalles
        return detalles

    def _actualizar_metadatos_desde_ytmusic(self, song_dict, resultado, completo=True):
        """
        completo=False (vista previa): no consulta el álbum, solo toma artista,
        álbum y una portada mediana del resultado. Es mucho más rápido.
        completo=True (al descargar): consulta el álbum para año y portada grande.
        """
        if not self._es_metadatos_publicos_sin_api(song_dict):
            return

        es_album_publico = (
            song_dict.get("metadata_source") == "spotify_public_album"
            or "/album/" in song_dict.get("url", "")
        )
        album_resultado = resultado.get("album") or {}
        album = album_resultado.get("name") if isinstance(album_resultado, dict) else None
        album_id = album_resultado.get("id") if isinstance(album_resultado, dict) else None
        year = resultado.get("year") or resultado.get("release_year")
        cover_url = (
            song_dict.get("cover_url")
            if es_album_publico
            else self._mejorar_url_yt(
                self._mejor_url_miniatura(resultado.get("thumbnails")),
                544 if completo else 300,
            )
        )

        if completo and album_id:
            album_details = self._detalles_album(album_id)
            if isinstance(album_details, dict):
                album = album_details.get("title") or album
                year = album_details.get("year") or year
                if not es_album_publico:
                    cover_url = (
                        self._mejor_url_miniatura(album_details.get("thumbnails"))
                        or cover_url
                    )

        # Si el scraping no pudo obtener el artista, se toma el de YouTube Music.
        if self._artista_desconocido(song_dict):
            artista = self._artista_desde_resultado(resultado)
            if artista:
                song_dict["artist"] = artista

        if album:
            song_dict["album"] = album
        if year:
            song_dict["year"] = str(year)
        # No se pisa una portada existente con un valor vacío.
        if cover_url:
            song_dict["cover_url"] = cover_url

    def _ytmusic_cache_key(self, song_dict):
        return (
            song_dict.get("name", "").casefold(),
            song_dict.get("artist", "").casefold(),
            song_dict.get("duration_ms", 0),
        )

    def _buscar_resultado_ytmusic(self, song_dict):
        cache_key = self._ytmusic_cache_key(song_dict)
        with self._ytmusic_lock:
            if cache_key in self._ytmusic_result_cache:
                return self._ytmusic_result_cache[cache_key]

        # La búsqueda de red va FUERA del lock para poder hacer varias a la vez.
        # Si no se conoce el artista, se busca solo por el título
        # para no contaminar la consulta con la palabra "Desconocido".
        if self._artista_desconocido(song_dict):
            query = song_dict['name']
        else:
            query = f"{song_dict['artist']} {song_dict['name']}"
        search_results = self.ytmusic.search(
            query,
            filter="songs",
            limit=5,
        )
        target_duration = song_dict.get("duration_ms", 0) / 1000
        selected_result = next(
            (
                result
                for result in search_results or []
                if result.get("videoId")
                and result.get("duration_seconds") is not None
                and abs(result["duration_seconds"] - target_duration) < 10
            ),
            None,
        )
        if selected_result is None:
            selected_result = next(
                (
                    result
                    for result in search_results or []
                    if result.get("videoId")
                ),
                None,
            )
        with self._ytmusic_lock:
            self._ytmusic_result_cache[cache_key] = selected_result
        return selected_result

    def obtener_metadatos_preview(self, song_dict):
        if not self._es_metadatos_publicos_sin_api(song_dict):
            return None
        # Solo se consulta si falta la portada o si el artista es desconocido.
        if song_dict.get("cover_url") and not self._artista_desconocido(song_dict):
            return None

        metadatos = dict(song_dict)

        # Paso 1: YouTube Music (con comparación de títulos tolerante).
        try:
            resultado = self._buscar_resultado_ytmusic(song_dict)
        except Exception as error:
            print(f"Aviso: falló la búsqueda en YouTube Music: {error}")
            resultado = None

        if self._resultado_es_confiable(song_dict, resultado):
            self._actualizar_metadatos_desde_ytmusic(
                metadatos,
                resultado,
                completo=False,
            )

        # Paso 2: si sigue sin portada, la portada oficial de Spotify.
        if not metadatos.get("cover_url"):
            self._completar_portada(metadatos)

        return {
            key: metadatos[key]
            for key in ("artist", "album", "year", "cover_url")
            if key in metadatos
        }

    def download_song(self, song_dict, formato, carpeta_destino):
        self.last_error = None
        if formato not in FORMATOS_SOPORTADOS:
            raise ValueError(
                "El formato de descarga seleccionado no está disponible."
            )

        # Antes de nada, intenta resolver el artista si el scraping no lo dio.
        # Así el nombre de archivo, la búsqueda, los tags y la letra usan el artista real.
        try:
            self._resolver_artista_desconocido(song_dict)
        except Exception as e:
            print(f"Aviso: no se pudo resolver el artista de '{song_dict.get('name')}': {e}")

        try:
            safe_title = "".join([c for c in song_dict['name'] if c.isalpha() or c.isdigit() or c in ' -_,']).rstrip()

            filename = f"{safe_title}.{formato}"
            output_path = os.path.join(carpeta_destino, filename)

            if os.path.exists(output_path) and os.path.getsize(output_path) > 1024:
                try:
                    audio_existente = None
                    if formato == 'mp3':
                        from mutagen.mp3 import MP3
                        audio_existente = MP3(output_path)
                    elif formato == 'm4a':
                        from mutagen.mp4 import MP4
                        audio_existente = MP4(output_path)
                    artista_existente = ""
                    if audio_existente and audio_existente.tags:
                        if formato == 'mp3':
                            artista_existente = str(audio_existente.tags.get('TPE1', ''))
                        elif formato == 'm4a':
                            artista_existente = audio_existente.tags.get('©ART', [''])[0]
                    if song_dict['artist'].lower() in artista_existente.lower():
                        self._completar_letra_si_falta(output_path, formato, song_dict)
                        return output_path
                    else:
                        safe_artist = "".join([c for c in song_dict['artist'] if c.isalpha() or c.isdigit() or c in ' -_,']).rstrip()
                        filename = f"{safe_title} - {safe_artist}.{formato}"
                        output_path = os.path.join(carpeta_destino, filename)

                        if os.path.exists(output_path) and os.path.getsize(output_path) > 1024:
                            self._completar_letra_si_falta(output_path, formato, song_dict)
                            return output_path

                        print(f"Artista diferente. Guardando como: {filename}")
                except Exception as e:
                    print(f"No se pudo leer los metadatos del archivo existente: {e}. Se procederá a descargar.")

            temp_download_path = os.path.join(carpeta_destino, f"tmp_{safe_title}")
            temp_output = os.path.join(carpeta_destino, f"final_{safe_title}.{formato}")
            temp_cover = os.path.join(carpeta_destino, f"tmp_cover_{safe_title}.jpg")

            for f in [f"{temp_download_path}.{formato}", temp_output, temp_cover]:
                if os.path.exists(f):
                    try: os.remove(f)
                    except: pass

            if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
                directorio_ffmpeg = sys._MEIPASS
            else:
                directorio_ffmpeg = os.path.abspath(".")

            ffmpeg_exe = os.path.join(directorio_ffmpeg, "ffmpeg.exe" if os.name == 'nt' else "ffmpeg")

            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': temp_download_path,
                'quiet': True,
                'no_warnings': True,
                'noplaylist': True,
                'ffmpeg_location': directorio_ffmpeg,
                'retries': 3,
                'fragment_retries': 3,
                'postprocessors': [{'key': 'FFmpegExtractAudio', 'preferredcodec': formato, 'preferredquality': '192'}]
            }
            descarga_correcta = False
            nombre_para_rescate = None

            try:
                selected_result = self._buscar_resultado_ytmusic(song_dict)
                if selected_result:
                    video_id = selected_result["videoId"]
                    video_title = selected_result.get('title', '')

                    url_youtube = f"https://www.youtube.com/watch?v={video_id}"

                    similitud = difflib.SequenceMatcher(None, song_dict['name'].lower(), video_title.lower()).ratio()

                    if similitud >= 0.80:
                        print(f"Coincidencia de metadatos alta ({similitud*100:.1f}%). Saltando verificacion de Shazam.")
                        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                            ydl.download([url_youtube])
                        self._actualizar_metadatos_desde_ytmusic(
                            song_dict,
                            selected_result,
                        )
                        descarga_correcta = True
                    else:
                        print(f"Coincidencia de metadatos baja ({similitud*100:.1f}%). Verificando con Shazam...")

                        # Si el resultado es confiable por otros criterios (título
                        # normalizado, duración), se aprovechan sus metadatos y portada.
                        if self._resultado_es_confiable(song_dict, selected_result):
                            self._actualizar_metadatos_desde_ytmusic(
                                song_dict,
                                selected_result,
                            )

                        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                            ydl.download([url_youtube])

                        downloaded_file = f"{temp_download_path}.{formato}"
                        if os.path.exists(downloaded_file):
                            shazam_ok, shazam_query, shazam_artista = self._verificar_audio(downloaded_file, song_dict['artist'], song_dict['name'])

                            if shazam_ok and shazam_query:
                                shazam_query_lower = shazam_query.lower()
                                titulo_spotify = song_dict['name'].lower()
                                sim_titulo = difflib.SequenceMatcher(None, titulo_spotify, shazam_query_lower).ratio()

                                if sim_titulo >= 0.70:
                                    nombre_para_rescate = shazam_query
                                    print(f"Shazam confirmado por similitud de titulo. Preparando rescate usando: {nombre_para_rescate}")
                                    # Si aún no se conoce el artista, se usa el que identificó Shazam.
                                    if self._artista_desconocido(song_dict) and shazam_artista:
                                        song_dict["artist"] = shazam_artista
                                else:
                                    print(f"Shazam se equivoco (dijo: '{shazam_query}' con {sim_titulo*100:.1f}% de similitud). Ignorando y usando metadatos de Spotify.")
                                    nombre_para_rescate = None

                                os.remove(downloaded_file)
                            else:
                                print("Shazam no pudo identificar. Pasando al rescate normal...")
                                os.remove(downloaded_file)
            except Exception as e:
                print(f"Aviso: Fallo en YouTube Music para '{song_dict['name']}. INTENTANDO DESCARGA DE FUENTE ALTERNATIVA")

            if not descarga_correcta:
                try:
                    if nombre_para_rescate:
                        query_rescate = nombre_para_rescate
                        print(f"Usando query de Shazam: {query_rescate}")
                    else:
                        clean_name = song_dict['name'].replace('-', ' ').replace('_', ' ')
                        if self._artista_desconocido(song_dict):
                            query_rescate = clean_name
                        else:
                            clean_artist = song_dict['artist'].replace('-', ' ').replace('_', ' ')
                            query_rescate = f"{clean_artist} {clean_name}"
                        print(f"Usando query de Spotify: {query_rescate}")

                    url_rescate = f"ytsearch1:{query_rescate}"

                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        ydl.download([url_rescate])

                    descarga_correcta = True
                    print(f"Rescate exitoso para '{song_dict['name']}'. Se acepta el audio.")

                except Exception as e:
                    raise Exception(f"Falló la descarga en ambas fuentes: {e}")

            if not descarga_correcta:
                raise Exception("No se pudo descargar el audio correcto.")

            downloaded_file = f"{temp_download_path}.{formato}"

            if not os.path.exists(downloaded_file):
                raise Exception("El archivo no se descargó correctamente.")

            # Respaldo: si ninguna fuente dio portada, se usa la oficial de Spotify.
            if not song_dict.get("cover_url"):
                self._completar_portada(song_dict)

            temp_cover_file = None
            if song_dict.get('cover_url'):
                try:
                    temp_cover_file = temp_cover
                    req = urllib.request.Request(song_dict['cover_url'], headers={'User-Agent': 'Mozilla/5.0'})
                    with urllib.request.urlopen(req) as response:
                        img = Image.open(io.BytesIO(response.read())).convert('RGB')
                        img = img.resize((500, 500), Image.Resampling.LANCZOS)
                        img.save(temp_cover_file, format='JPEG', quality=95)
                except Exception as e:
                    print(f"Error preparando portada: {e}")
                    temp_cover_file = None

            letra = None
            try:
                letra = syncedlyrics.search(f"{song_dict['artist']} - {song_dict['name']}")
            except Exception as error:
                print(f"No se pudo buscar la letra de {song_dict['name']}: {error}")

            if formato in FORMATOS_SOPORTADOS:
                comando = [ffmpeg_exe, '-y', '-i', downloaded_file]

                if temp_cover_file and os.path.exists(temp_cover_file):
                    comando.extend(['-i', temp_cover_file])

                if formato == 'mp3':
                    comando.extend(['-map', '0:a'])
                    if temp_cover_file:
                        comando.extend(['-map', '1:v', '-c:v', 'copy', '-id3v2_version', '3'])
                        comando.extend(['-metadata:s:v', 'title="Album cover"', '-metadata:s:v', 'comment="Cover (front)"'])
                    comando.extend(['-metadata', f'title={song_dict["name"]}'])
                    comando.extend(['-metadata', f'artist={song_dict["artist"]}'])
                    comando.extend(['-metadata', f'album={song_dict["album"]}'])
                    comando.extend(['-metadata', f'date={song_dict["year"]}'])
                    comando.extend(['-codec:a', 'copy', temp_output])

                elif formato == 'm4a':
                    comando.extend(['-map', '0:a'])
                    if temp_cover_file:
                        comando.extend(['-map', '1:v', '-c:v', 'copy', '-disposition:v', 'attached_pic'])
                    comando.extend(['-metadata', f'title={song_dict["name"]}'])
                    comando.extend(['-metadata', f'artist={song_dict["artist"]}'])
                    comando.extend(['-metadata', f'album={song_dict["album"]}'])
                    comando.extend(['-metadata', f'date={song_dict["year"]}'])
                    comando.extend(['-codec:a', 'copy', temp_output])

                subprocess.run(comando, check=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)

                os.remove(downloaded_file)
                os.replace(temp_output, output_path)

            if letra:
                try:
                    guardar_letra(output_path, formato, letra)
                except Exception as e:
                    print(f"No se pudo incrustar la letra en {song_dict['name']}: {e}")

            if temp_cover_file and os.path.exists(temp_cover_file):
                os.remove(temp_cover_file)

            return output_path
        except Exception as e:
            self.last_error = str(e)
            try:
                with open("error_debug.txt", "a", encoding="utf-8") as f:
                    f.write(f"Error al descargar '{song_dict['name']}':\n{str(e)}\n{'-'*40}\n")
            except: pass
            print(f"Error al descargar {song_dict['name']}: {e}")

            if 'temp_download_path' in locals():
                if os.path.exists(f"{temp_download_path}.{formato}"): os.remove(f"{temp_download_path}.{formato}")
            return None

    @staticmethod
    def _completar_letra_si_falta(ruta_audio, formato, song_dict):
        ruta_lrc = os.path.splitext(ruta_audio)[0] + ".lrc"
        if os.path.exists(ruta_lrc):
            return
        try:
            buscar_y_guardar_letra(
                ruta_audio,
                formato,
                song_dict["artist"],
                song_dict["name"],
            )
        except Exception as error:
            print(f"No se pudo actualizar la letra de {song_dict['name']}: {error}")