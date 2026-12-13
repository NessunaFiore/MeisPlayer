#ScrapingSinApi.py
import re
import json
import html as html_lib
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen


class _PlaylistHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tracks = []
        self.cover_url = None
        self._track = None
        self._capture = None
        self._inside_explicit_tag = False

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        test_id = attributes.get("data-testid", "")

        if tag == "img" and self.cover_url is None:
            self.cover_url = attributes.get("src")

        if tag == "li" and re.fullmatch(r"tracklist-row-\d+", test_id):
            self._track = {
                "name": "",
                "artist": "",
                "duration_str": "",
                "track_id": "",
                "cover_url": None,
            }

        if self._track is None:
            return

        # Portada propia de la fila (si Spotify la incluye en el HTML).
        # Con esto no hace falta buscar la portada en YouTube Music.
        if tag == "img" and self._track.get("cover_url") is None:
            source = attributes.get("src")
            if source:
                self._track["cover_url"] = source

        # Captura el ID de la canción para poder pedir su portada por oEmbed.
        if tag == "a" and not self._track["track_id"]:
            match = re.search(r"/track/([A-Za-z0-9]+)", attributes.get("href") or "")
            if match:
                self._track["track_id"] = match.group(1)

        if tag == "span" and test_id == "tag":
            self._inside_explicit_tag = True
        elif tag == "h3":
            self._capture = "name"
        elif tag == "h4":
            self._capture = "artist"
        elif tag == "div" and test_id == "duration-cell":
            self._capture = "duration_str"

    def handle_endtag(self, tag):
        if tag == "span" and self._inside_explicit_tag:
            self._inside_explicit_tag = False
        elif tag in ("h3", "h4"):
            self._capture = None
        elif tag == "div" and self._capture == "duration_str":
            self._capture = None
        elif tag == "li" and self._track is not None:
            name = self._track["name"].strip()
            artist = self._track["artist"].strip()
            duration_str = self._track["duration_str"].strip()
            duration_ms = _duration_to_milliseconds(duration_str)
            if name and artist and duration_ms is not None:
                self._track["duration_ms"] = duration_ms
                self.tracks.append(self._track)
            self._track = None
            self._capture = None
            self._inside_explicit_tag = False

    def handle_data(self, data):
        if (
            self._track is not None
            and self._capture is not None
            and not self._inside_explicit_tag
        ):
            self._track[self._capture] += data


def _duration_to_milliseconds(duration):
    parts = duration.split(":")
    if not parts or any(not part.isdigit() for part in parts):
        return None

    seconds = 0
    for part in parts:
        seconds = seconds * 60 + int(part)
    return seconds * 1000


def _limpiar_texto(texto):
    if not isinstance(texto, str):
        return ""
    return html_lib.unescape(texto).replace("\xa0", " ").strip()


def _duration_to_str(milliseconds):
    if not milliseconds:
        return "--:--"
    minutes, seconds = divmod(int(milliseconds) // 1000, 60)
    return f"{minutes}:{seconds:02d}"


class ScrapingSinApi:
    MAX_PLAYLIST_TRACKS = 100
    USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    )

    @staticmethod
    def spotify_resource_from_url(url):
        spotify_uri = re.fullmatch(
            r"spotify:(playlist|album|track):([A-Za-z0-9]+)",
            url.strip().split("?", 1)[0],
            re.IGNORECASE,
        )
        if spotify_uri:
            return spotify_uri.group(1).lower(), spotify_uri.group(2)

        parsed_url = urlparse(url)
        if parsed_url.netloc.lower() not in {
            "open.spotify.com",
            "www.spotify.com",
        }:
            return None, None

        match = re.match(
            r"^/(?:intl-[a-z]{2}(?:-[A-Z]{2})?/)?"
            r"(playlist|album|track)/([A-Za-z0-9]+)(?:/|$)",
            parsed_url.path,
            re.IGNORECASE,
        )
        if not match:
            return None, None
        return match.group(1).lower(), match.group(2)

    @classmethod
    def playlist_id_from_url(cls, url):
        resource_type, resource_id = cls.spotify_resource_from_url(url)
        return resource_id if resource_type == "playlist" else None

    @classmethod
    def supports_url(cls, url):
        resource_type, _ = cls.spotify_resource_from_url(url)
        return resource_type in ("playlist", "album", "track")

    @classmethod
    def _oembed(cls, resource_url):
        """
        Consulta el oEmbed público de Spotify para una playlist, álbum o
        canción. Devuelve un dict con 'title' (nombre real del recurso) y
        'thumbnail_url' (portada), o {} si no se pudo obtener.
        """
        if not resource_url:
            return {}
        try:
            request = Request(
                "https://open.spotify.com/oembed?url=" + quote(resource_url, safe=""),
                headers={"User-Agent": cls.USER_AGENT},
            )
            with urlopen(request, timeout=10) as response:
                data = json.loads(response.read().decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception as error:
            print(f"Aviso: no se pudo consultar oEmbed de Spotify: {error}")
            return {}

    @classmethod
    def portada_de_track(cls, track_url):
        """
        Devuelve la portada oficial de una canción de Spotify (vía oEmbed)
        o None si no se pudo obtener.
        """
        return cls._oembed(track_url).get("thumbnail_url") or None

    @classmethod
    def _abrir_url(cls, url, timeout=15, accept="*/*"):
        request = Request(
            url,
            headers={
                "User-Agent": cls.USER_AGENT,
                "Accept": accept,
                "Accept-Language": "es,en;q=0.8",
            },
        )
        with urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8", errors="replace")

    @staticmethod
    def _next_data_entity(page_html):
        """La página embed trae un JSON (__NEXT_DATA__) con nombre, artistas y duración."""
        match = re.search(
            r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>',
            page_html,
            re.DOTALL,
        )
        if not match:
            return {}
        try:
            data = json.loads(match.group(1))
            entity = data["props"]["pageProps"]["state"]["data"]["entity"]
            return entity if isinstance(entity, dict) else {}
        except (ValueError, KeyError, TypeError):
            return {}

    @staticmethod
    def _cover_de_entity(entity):
        cover = entity.get("coverArt")
        sources = cover.get("sources") if isinstance(cover, dict) else None
        valid = [
            source for source in sources or []
            if isinstance(source, dict) and source.get("url")
        ]
        if not valid:
            return None
        best = max(valid, key=lambda s: (s.get("width") or 0) * (s.get("height") or 0))
        return best["url"]

    @staticmethod
    def _artista_de_entity(entity):
        for artist in entity.get("artists") or []:
            if isinstance(artist, dict) and artist.get("name"):
                return _limpiar_texto(artist["name"])
        return _limpiar_texto(entity.get("subtitle"))

    def _buscar_track(self, track_url, embed_url):
        oembed = self._oembed(track_url)

        # El oEmbed solo da título y miniatura; artista y duración salen de la página embed.
        entity = {}
        try:
            entity = self._next_data_entity(
                self._abrir_url(embed_url, timeout=10, accept="text/html")
            )
        except Exception as error:
            print(f"Aviso: no se pudo leer la página embed de la canción: {error}")

        name = (
            _limpiar_texto(oembed.get("title"))
            or _limpiar_texto(entity.get("name"))
            or _limpiar_texto(entity.get("title"))
        )
        if not name:
            raise RuntimeError("No se pudieron obtener los metadatos de la canción.")

        artist = self._artista_de_entity(entity) or "Desconocido"
        duration = entity.get("duration")
        duration_ms = int(duration) if isinstance(duration, (int, float)) else 0
        cover_url = oembed.get("thumbnail_url") or self._cover_de_entity(entity)

        return [{
            "name": name,
            "artist": artist,
            "url": track_url,
            "track_url": track_url,
            "album": "Desconocido",
            "duration_ms": duration_ms,
            "duration_str": _duration_to_str(duration_ms),
            "year": "Desconocido",
            "cover_url": cover_url,
            "metadata_source": "spotify_public_track",
        }]

    def search_songs(self, url):
        resource_type, resource_id = self.spotify_resource_from_url(url)
        if resource_type not in ("playlist", "album", "track"):
            raise ValueError(
                "El modo sin API solo admite enlaces públicos a playlists, "
                "álbumes o canciones individuales de Spotify."
            )

        if resource_type == "track":
            return self._buscar_track(
                f"https://open.spotify.com/track/{resource_id}",
                f"https://open.spotify.com/embed/track/{resource_id}",
            )

        embed_url = (
            f"https://open.spotify.com/embed/{resource_type}/{resource_id}"
        )
        request = Request(
            embed_url,
            headers={
                "User-Agent": self.USER_AGENT,
                "Accept": "text/html",
                "Accept-Language": "es,en;q=0.8",
            },
        )

        try:
            with urlopen(request, timeout=20) as response:
                html = response.read().decode("utf-8", errors="replace")
        except HTTPError as error:
            raise RuntimeError(
                f"Spotify respondió con HTTP {error.code} al leer el recurso."
            ) from error
        except URLError as error:
            raise RuntimeError(
                f"No se pudo conectar con la página pública de Spotify: {error.reason}"
            ) from error

        parser = _PlaylistHTMLParser()
        parser.feed(html)
        parser.close()

        if not parser.tracks:
            raise RuntimeError(
                "Spotify no mostró canciones. El recurso puede ser privado, "
                "estar vacío o haber cambiado el formato de su página."
            )

        spotify_url = f"https://open.spotify.com/{resource_type}/{resource_id}"
        metadata_source = f"spotify_public_{resource_type}"
        tracks = (
            parser.tracks[: self.MAX_PLAYLIST_TRACKS]
            if resource_type == "playlist"
            else parser.tracks
        )
        songs = []
        for track in tracks:
            duration_seconds = track["duration_ms"] // 1000
            minutes, seconds = divmod(duration_seconds, 60)
            # Álbum: todas las canciones comparten la portada del álbum.
            # Playlist: cada fila trae la suya (o None y se completa luego).
            cover_url = (
                parser.cover_url
                if resource_type == "album"
                else track.get("cover_url")
            )
            songs.append(
                {
                    "name": track["name"],
                    "artist": track["artist"],
                    "url": spotify_url,
                    "track_url": (
                        f"https://open.spotify.com/track/{track['track_id']}"
                        if track.get("track_id")
                        else None
                    ),
                    "album": "Desconocido",
                    "duration_ms": track["duration_ms"],
                    "duration_str": f"{minutes}:{seconds:02d}",
                    "year": "Desconocido",
                    "cover_url": cover_url,
                    "metadata_source": metadata_source,
                }
            )
        return songs