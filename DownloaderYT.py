# DownloaderYT.py
import os
import sys
import time
import re
import yt_dlp
import subprocess
import io
import urllib.request
import difflib
from PIL import Image
import syncedlyrics
from lyrics_utils import buscar_y_guardar_letra, guardar_letra
from Downloader import FORMATOS_SOPORTADOS
from meisplayer.integrations.youtube_auth import youtube_auth_service


def obtener_ruta_ffmpeg():
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        return sys._MEIPASS
    return os.path.abspath(".")


class MusicDownloaderYT:
    def __init__(self):
        self.last_error = None
        self.ytmusic = youtube_auth_service.create_ytmusic_client()

    def refresh_youtube_client(self):
        self.ytmusic = youtube_auth_service.create_ytmusic_client()

    @staticmethod
    def _incrustar_portada(ruta_audio, formato, ruta_portada):
        with open(ruta_portada, 'rb') as archivo:
            datos_portada = archivo.read()

        if formato == 'mp3':
            from mutagen.id3 import APIC, ID3
            from mutagen.mp3 import MP3

            audio = MP3(ruta_audio, ID3=ID3)
            if audio.tags is None:
                audio.add_tags()
            audio.tags.delall('APIC')
            audio.tags.add(APIC(
                encoding=3,
                mime='image/jpeg',
                type=3,
                desc='Cover',
                data=datos_portada,
            ))
            audio.save(v2_version=3)
        elif formato == 'm4a':
            from mutagen.mp4 import MP4, MP4Cover

            audio = MP4(ruta_audio)
            audio['covr'] = [MP4Cover(datos_portada, imageformat=MP4Cover.FORMAT_JPEG)]
            audio.save()

    @staticmethod
    def _normalizar_titulo(titulo):
        titulo = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", titulo.lower())
        titulo = re.sub(
            r"\b(official|video|audio|lyrics|lyric|visualizer|hd|4k|music|topic)\b",
            " ",
            titulo,
        )
        return " ".join(re.sub(r"[^\w\s]", " ", titulo).split())

    @staticmethod
    def _duracion_a_segundos(duracion):
        if isinstance(duracion, (int, float)):
            return int(duracion)
        if not isinstance(duracion, str) or not duracion.strip():
            return None
        try:
            partes = [int(parte) for parte in duracion.split(":")]
            segundos = 0
            for parte in partes:
                segundos = segundos * 60 + parte
            return segundos
        except ValueError:
            return None

    @staticmethod
    def _url_portada_alta_resolucion(url):
        if not url:
            return url
        return re.sub(
            r'=(?:w\d+-h\d+|s\d+)(?:-[a-zA-Z0-9-]+)?(?=$|[?&#])',
            '=s0',
            url,
            count=1,
        )

    @classmethod
    def _urls_portada_alta_resolucion(cls, miniaturas):
        miniaturas = sorted(
            miniaturas or [],
            key=lambda imagen: (imagen.get('width') or 0) * (imagen.get('height') or 0),
            reverse=True,
        )
        urls = []
        for imagen in miniaturas:
            url = imagen.get('url')
            if not url:
                continue
            alta_resolucion = cls._url_portada_alta_resolucion(url)
            for candidata in (alta_resolucion, url):
                if candidata not in urls:
                    urls.append(candidata)
        return urls

    def _buscar_metadatos_ytmusic(self, titulo_video, artista_video, duracion_video):
        try:
            query = f"{titulo_video} {artista_video}".strip()
            resultados = self.ytmusic.search(query, filter="songs", limit=10)
        except Exception as error:
            print(f"Aviso: no se pudieron buscar metadatos en YouTube Music: {error}")
            return None

        titulo_normalizado = self._normalizar_titulo(titulo_video)
        if not titulo_normalizado or not duracion_video:
            return None

        candidatos = []
        for resultado in resultados or []:
            duracion_candidata = self._duracion_a_segundos(
                resultado.get('duration_seconds')
            )
            if duracion_candidata is None:
                duracion_candidata = self._duracion_a_segundos(
                    resultado.get('duration')
                )
            if duracion_candidata is None:
                continue

            diferencia = abs(duracion_video - duracion_candidata)
            if diferencia > 6:
                continue

            titulo_candidato = self._normalizar_titulo(resultado.get('title', ''))
            if not titulo_candidato:
                continue
            similitud = difflib.SequenceMatcher(
                None, titulo_normalizado, titulo_candidato
            ).ratio()
            if (
                titulo_normalizado not in titulo_candidato
                and titulo_candidato not in titulo_normalizado
                and similitud < 0.7
            ):
                continue

            candidatos.append((diferencia, -similitud, resultado))

        if not candidatos:
            return None

        _, _, resultado = min(candidatos, key=lambda candidato: (candidato[0], candidato[1]))
        artistas = resultado.get('artists') or []
        if isinstance(artistas, str):
            artista = artistas
        else:
            artista = ', '.join(
                item.get('name', '') if isinstance(item, dict) else str(item)
                for item in artistas
                if item
            )
        album = resultado.get('album') or {}
        album = album.get('name', '') if isinstance(album, dict) else str(album)
        miniaturas = resultado.get('thumbnails') or []
        year = resultado.get('year') or resultado.get('release_year')

        return {
            'name': resultado.get('title') or titulo_video,
            'artist': artista or artista_video,
            'album': album or 'YouTube',
            'year': str(year) if year else 'Desconocido',
            'cover_url': self._urls_portada_alta_resolucion(miniaturas)[0]
            if miniaturas else None,
            'cover_urls': self._urls_portada_alta_resolucion(miniaturas),
        }

    def search_songs(self, url):
        es_radio = "list=RD" in url or "start_radio=1" in url
        es_playlist_real = "list=" in url and not es_radio

        songs = []

        if es_playlist_real:
            print("Detectada Playlist Real de YouTube. Extrayendo todos los videos...")
            with youtube_auth_service.ytdlp_cookiefile() as cookiefile:
                ydl_opts = {
                    'quiet': True,
                    'no_warnings': True,
                    'skip_download': True,
                    'extract_flat': True,
                    'ignoreerrors': True,
                    'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                }
                if cookiefile:
                    ydl_opts['cookiefile'] = cookiefile
                try:
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        info = ydl.extract_info(url, download=False)
                        if not isinstance(info, dict):
                            raise ValueError("YouTube no devolvió información de la playlist.")
                        if 'entries' in info:
                            for entry in info['entries'] or ():
                                if entry is None:
                                    continue

                                titulo = entry.get('title', 'Desconocido')
                                artista = entry.get('uploader', 'Desconocido')

                                if artista.endswith(" - Topic"):
                                    artista = artista[:-8]

                                duration = entry.get('duration', 0) or 0
                                video_id = entry.get('id')
                                if not video_id:
                                    continue
                                thumbnail = entry.get('thumbnail')
                                if not thumbnail and video_id:
                                    thumbnail = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"

                                songs.append({
                                    'name': titulo,
                                    'artist': artista,
                                    'url': f"https://www.youtube.com/watch?v={video_id}",
                                    'ytmusic_id': video_id,
                                    'album': 'YouTube',
                                    'duration_ms': int(duration) * 1000,
                                    'duration_str': time.strftime('%M:%S', time.gmtime(int(duration))),
                                    'year': 'Desconocido',
                                    'cover_url': thumbnail
                                })
                        return songs
                except Exception as e:
                    youtube_auth_service.notify_possible_expiration(str(e))
                    print(f"Error obteniendo metadatos de Playlist: {e}")
                    raise RuntimeError(f"No se pudo cargar la playlist de YouTube: {e}") from e

        else:
            print("Detectada Radio o Video Individual. Extrayendo solo este video...")
            match = re.search(r'(?:v=|youtu\.be/)([a-zA-Z0-9_-]{11})', url)
            if not match:
                return []

            video_id = match.group(1)
            url_limpia = f"https://www.youtube.com/watch?v={video_id}"

            with youtube_auth_service.ytdlp_cookiefile() as cookiefile:
                ydl_opts = {
                    'quiet': True,
                    'no_warnings': True,
                    'skip_download': True,
                    'noplaylist': True,
                }
                if cookiefile:
                    ydl_opts['cookiefile'] = cookiefile
                try:
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        info = ydl.extract_info(url_limpia, download=False)
                        datos_cancion = {
                            'name': info.get('title', 'Desconocido'),
                            'artist': info.get('uploader', 'Desconocido'),
                            'album': 'YouTube',
                            'year': 'Desconocido',
                            'cover_url': info.get('thumbnail'),
                        }

                        titulo = datos_cancion['name']
                        artista = datos_cancion['artist']

                        if artista.endswith(" - Topic"):
                            artista = artista[:-8]

                        duracion = info.get('duration', 0) or 0
                        upload_date = info.get('upload_date', '')
                        year = datos_cancion['year']
                        if upload_date and isinstance(upload_date, str) and len(upload_date) >= 4:
                            year = datos_cancion['year'] if year != 'Desconocido' else upload_date[:4]

                        thumbnail = datos_cancion['cover_url']
                        if not thumbnail:
                            thumbnail = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"

                        return [{
                            'name': titulo,
                            'artist': artista,
                            'url': url_limpia,
                            'ytmusic_id': video_id,
                            'album': datos_cancion['album'],
                            'duration_ms': int(duracion) * 1000,
                            'duration_str': time.strftime('%M:%S', time.gmtime(int(duracion))),
                            'year': year,
                            'cover_url': thumbnail
                        }]
                except Exception as e:
                    youtube_auth_service.notify_possible_expiration(str(e))
                    print(f"Error obteniendo metadatos de YouTube: {e}")
                    raise RuntimeError(f"No se pudo cargar el video de YouTube: {e}") from e

    def download_song(self, song_dict, formato, carpeta_destino, progress_callback=None):
        self.last_error = None
        if formato not in FORMATOS_SOPORTADOS:
            raise ValueError(
                "El formato de descarga seleccionado no está disponible."
            )
        downloaded_file = None
        temp_output = None
        temp_cover = None
        try:
            metadata_info = None
            with youtube_auth_service.ytdlp_cookiefile() as cookiefile:
                info_opts = {
                    'quiet': True,
                    'no_warnings': True,
                    'skip_download': True,
                    'noplaylist': True,
                }
                if cookiefile:
                    info_opts['cookiefile'] = cookiefile
                try:
                    with yt_dlp.YoutubeDL(info_opts) as ydl:
                        metadata_info = ydl.extract_info(
                            song_dict['url'],
                            download=False,
                        )
                except Exception as error:
                    youtube_auth_service.notify_possible_expiration(str(error))
                    print(f"Aviso: no se pudieron leer los datos del video de YouTube: {error}")

                metadata_info = metadata_info if isinstance(metadata_info, dict) else {}
                titulo_video = song_dict.get('name', 'Desconocido')
                artista_video = song_dict.get('artist', 'Desconocido')
                duracion_video = self._duracion_a_segundos(metadata_info.get('duration'))
                if duracion_video is None:
                    duracion_video = (song_dict.get('duration_ms') or 0) / 1000

                metadatos_ytmusic = self._buscar_metadatos_ytmusic(
                    titulo_video,
                    artista_video,
                    duracion_video,
                )
                if metadatos_ytmusic:
                    song_dict.update(metadatos_ytmusic)

                safe_title = "".join([c for c in song_dict['name'] if c.isalpha() or c.isdigit() or c in ' -_,']).rstrip()
                if not safe_title:
                    safe_title = "audio_youtube"
                filename = f"{safe_title}.{formato}"
                output_path = os.path.join(carpeta_destino, filename)

                temp_download_path = os.path.join(carpeta_destino, f"tmp_{safe_title}")
                downloaded_file = f"{temp_download_path}.{formato}"
                temp_output = os.path.join(carpeta_destino, f"final_{safe_title}.{formato}")
                temp_cover = os.path.join(carpeta_destino, f"tmp_cover_{safe_title}.jpg")

                video_id = metadata_info.get('id')
                if not video_id:
                    match = re.search(r'(?:v=|youtu\.be/)([a-zA-Z0-9_-]{11})', song_dict['url'])
                    video_id = match.group(1) if match else None
                if video_id:
                    song_dict['ytmusic_id'] = video_id

                if metadatos_ytmusic:
                    cover_urls = song_dict.get('cover_urls') or [song_dict.get('cover_url')]
                else:
                    cover_urls = [
                        metadata_info.get('thumbnail') or song_dict.get('cover_url')
                    ]
                if not any(cover_urls) and video_id:
                    cover_urls = [f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"]

                mejor_portada = None
                cover_ready = False
                for cover_url in dict.fromkeys(url for url in cover_urls if url):
                    try:
                        request = urllib.request.Request(
                            cover_url,
                            headers={'User-Agent': 'Mozilla/5.0'},
                        )
                        with urllib.request.urlopen(request, timeout=15) as response:
                            portada = Image.open(io.BytesIO(response.read())).convert('RGB')
                            resolucion = portada.width * portada.height
                            if mejor_portada is None or resolucion > mejor_portada[0]:
                                mejor_portada = (resolucion, portada.copy())
                    except Exception as error:
                        print(f"Aviso: no se pudo descargar una portada de YouTube Music: {error}")

                if mejor_portada:
                    mejor_portada[1].save(temp_cover, format='JPEG', quality=95, subsampling=0)
                    cover_ready = True

                if os.path.exists(output_path) and os.path.getsize(output_path) > 1024:
                    if cover_ready:
                        try:
                            self._incrustar_portada(output_path, formato, temp_cover)
                        except Exception as error:
                            print(f"Aviso: no se pudo añadir la miniatura al archivo existente: {error}")
                    ruta_lrc = os.path.splitext(output_path)[0] + ".lrc"
                    if not os.path.exists(ruta_lrc):
                        try:
                            buscar_y_guardar_letra(
                                output_path,
                                formato,
                                song_dict["artist"],
                                song_dict["name"],
                            )
                        except Exception as error:
                            print(f"Aviso: no se pudo actualizar la letra de {song_dict['name']}: {error}")
                    return output_path

                directorio_ffmpeg = obtener_ruta_ffmpeg()

                def _hook(d):
                    if not callable(progress_callback):
                        return
                    status = d.get("status", "")
                    if status == "downloading":
                        total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                        done = d.get("downloaded_bytes") or 0
                        pct = int(min(99, (done * 100) // total)) if total > 0 else 0
                        spd = d.get("speed") or 0
                        if spd >= 1024 * 1024:
                            spd_str = f"{spd / (1024 * 1024):.1f} MB/s"
                        elif spd >= 1024:
                            spd_str = f"{spd / 1024:.0f} KB/s"
                        else:
                            spd_str = ""
                        progress_callback(pct, spd_str, "downloading")
                    elif status == "finished":
                        progress_callback(99, "", "converting")

                ydl_opts = {
                    'format': 'bestaudio/best',
                    'outtmpl': temp_download_path,
                    'quiet': True,
                    'no_warnings': True,
                    'noplaylist': True,
                    'ffmpeg_location': directorio_ffmpeg,
                    'retries': 3,
                    'fragment_retries': 3,
                    'progress_hooks': [_hook],
                    'postprocessors': [
                        {
                            'key': 'FFmpegExtractAudio',
                            'preferredcodec': formato,
                            'preferredquality': '192',
                        }
                    ]
                }
                if cookiefile:
                    ydl_opts['cookiefile'] = cookiefile

                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([song_dict['url']])

            if not os.path.exists(downloaded_file):
                raise Exception("El archivo no se descargó correctamente.")

            ffmpeg_exe = os.path.join(directorio_ffmpeg, "ffmpeg.exe" if os.name == 'nt' else "ffmpeg")
            comando = [
                ffmpeg_exe, '-y', '-i', downloaded_file,
                '-map', '0:a',
                '-metadata', f'title={song_dict["name"]}',
                '-metadata', f'artist={song_dict["artist"]}',
                '-metadata', f'album={song_dict.get("album", "YouTube")}',
                '-metadata', f'date={song_dict.get("year", "Desconocido")}',
                '-codec:a', 'copy',
                temp_output,
            ]

            subprocess.run(comando, check=True, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)

            os.remove(downloaded_file)
            os.replace(temp_output, output_path)
            if cover_ready:
                try:
                    self._incrustar_portada(output_path, formato, temp_cover)
                except Exception as error:
                    print(f"Aviso: no se pudo incrustar la miniatura del video: {error}")

            try:
                letra = syncedlyrics.search(
                    f"{song_dict['artist']} - {song_dict['name']}"
                )
            except Exception as error:
                print(f"Aviso: no se pudo buscar la letra de {song_dict['name']}: {error}")
                letra = None

            if letra:
                try:
                    guardar_letra(output_path, formato, letra)
                except Exception as error:
                    print(f"Aviso: no se pudo incrustar la letra de {song_dict['name']}: {error}")

            return output_path
        except Exception as e:
            self.last_error = str(e)
            youtube_auth_service.notify_possible_expiration(str(e))
            print(f"Error al descargar desde YouTube {song_dict['name']}: {e}")
            return None
        finally:
            for archivo_temporal in (downloaded_file, temp_output, temp_cover):
                if archivo_temporal and os.path.exists(archivo_temporal):
                    try:
                        os.remove(archivo_temporal)
                    except OSError as error:
                        print(f"Aviso: no se pudo eliminar el archivo temporal {archivo_temporal}: {error}")