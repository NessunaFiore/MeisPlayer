"""Implementación de StreamingProvider para YouTube Music usando ytmusicapi + yt-dlp."""

import re
from typing import List, Optional

from meisplayer.integrations.youtube_auth import youtube_auth_service
from meisplayer.player.stream_resolver import stream_resolver
from meisplayer.streaming.base import StreamingProvider, StreamingSection, StreamingTrack


def _fmt_duration(seconds: float) -> str:
    s = int(max(0, seconds or 0))
    return f"{s // 60}:{s % 60:02d}" if s > 0 else ""


def _best_cover_url(thumbnails: Optional[list], size: int = 240) -> str:
    if not thumbnails or not isinstance(thumbnails, list):
        return ""
    valid = [t for t in thumbnails if isinstance(t, dict) and t.get("url")]
    if not valid:
        return ""
    best = max(valid, key=lambda t: (t.get("width") or 0) * (t.get("height") or 0))
    url = str(best.get("url") or "")
    return re.sub(
        r"=(?:w\d+-h\d+|s\d+)(?:-[a-zA-Z0-9-]+)?(?=$|[?&#])",
        f"=w{size}-h{size}-l90-rj",
        url,
        count=1,
    )


class YouTubeMusicProvider(StreamingProvider):
    """Proveedor principal de streaming basado en YouTube Music."""

    provider_id = "ytmusic"
    display_name = "YouTube Music"
    description = "Catálogo de música, mixes, novedades, tendencias y radio de YouTube Music."
    terms_url = "https://music.youtube.com"

    def __init__(self) -> None:
        self._client = youtube_auth_service.create_ytmusic_client()

    def refresh_session(self) -> None:
        self._client = youtube_auth_service.create_ytmusic_client()

    def is_available(self) -> bool:
        return self._client is not None

    def get_terms_notice(self) -> str:
        return (
            "YouTube Music: el audio se reproduce en streaming directo sin anuncios "
            "ni almacenamiento en biblioteca; sujeto a los términos de YouTube Music."
        )

    def _parse_song_item(self, item: dict) -> Optional[StreamingTrack]:
        if not isinstance(item, dict):
            return None
        vid = str(item.get("videoId") or "").strip()
        if not vid:
            return None

        title = str(item.get("title") or "Sin título").strip()
        artists_raw = item.get("artists") or []
        if isinstance(artists_raw, str):
            artist = artists_raw.strip() or "Desconocido"
        else:
            artist = (
                ", ".join(
                    a.get("name", "") if isinstance(a, dict) else str(a)
                    for a in artists_raw
                    if a
                ).strip()
                or "Desconocido"
            )

        album_obj = item.get("album")
        album = (
            str(album_obj.get("name") or "").strip()
            if isinstance(album_obj, dict)
            else str(album_obj or "").strip()
        )

        dur_s = item.get("duration_seconds")
        try:
            duration_s = float(dur_s) if dur_s is not None else 0.0
        except (TypeError, ValueError):
            duration_s = 0.0

        dur_str = str(item.get("duration") or "").strip()
        if not dur_str and duration_s > 0:
            dur_str = _fmt_duration(duration_s)

        cover_url = _best_cover_url(item.get("thumbnails"), size=240)
        if not cover_url:
            cover_url = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"

        return StreamingTrack(
            track_id=vid,
            title=title,
            artist=artist,
            album=album,
            provider_id=self.provider_id,
            url=f"https://music.youtube.com/watch?v={vid}",
            duration_s=duration_s,
            duration_str=dur_str,
            cover_url=cover_url,
            ytmusic_id=vid,
        )

    def _collect_account_playlist_tracks(self) -> tuple[List[StreamingTrack], List[str]]:
        """Obtiene pistas reales y artistas de las playlists de YouTube vinculadas vía OAuth."""
        account_tracks: List[StreamingTrack] = []
        seed_artists: List[str] = []
        seen_ids = set()
        seen_artists = set()

        if not youtube_auth_service.is_oauth_authenticated():
            return account_tracks, seed_artists

        try:
            token = youtube_auth_service._get_valid_oauth_access_token()
            if not token:
                return account_tracks, seed_artists
            playlists = youtube_auth_service.oauth_client.list_playlists(token)[:3]
            for pl in playlists:
                pl_id = pl.get("playlist_id")
                if not pl_id:
                    continue
                details = youtube_auth_service.oauth_client.fetch_playlist_details(token, pl_id)
                for raw in (details.get("tracks") or [])[:10]:
                    vid = str(raw.get("ytmusic_id") or "")
                    if not vid or vid in seen_ids:
                        continue
                    seen_ids.add(vid)
                    artist = str(raw.get("artist") or "Desconocido").strip()
                    cover_url = str(raw.get("cover_url") or "") or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
                    account_tracks.append(
                        StreamingTrack(
                            track_id=vid,
                            title=str(raw.get("title") or "Sin título"),
                            artist=artist,
                            album=str(raw.get("album") or pl.get("title") or ""),
                            provider_id=self.provider_id,
                            url=f"https://music.youtube.com/watch?v={vid}",
                            duration_s=0.0,
                            duration_str="",
                            cover_url=cover_url,
                            ytmusic_id=vid,
                        )
                    )
                    art_low = artist.casefold()
                    if artist and art_low not in ("desconocido", "") and art_low not in seen_artists:
                        seen_artists.add(art_low)
                        seed_artists.append(artist)
                    if len(account_tracks) >= 16:
                        break
                if len(account_tracks) >= 16:
                    break
        except Exception:
            pass

        return account_tracks, seed_artists

    def _collect_tracks_from_home(self, authenticated: bool) -> List[StreamingTrack]:
        collected: List[StreamingTrack] = []
        seen_ids = set()

        def _add_raw(raw_list):
            for raw in raw_list or []:
                trk = self._parse_song_item(raw)
                if trk and trk.track_id not in seen_ids:
                    seen_ids.add(trk.track_id)
                    collected.append(trk)

        if authenticated and youtube_auth_service.is_authenticated():
            if youtube_auth_service.is_oauth_authenticated():
                account_tracks, seed_artists = self._collect_account_playlist_tracks()
                for artist in seed_artists[:4]:
                    try:
                        res = self._client.search(f"{artist} audio", filter="songs", limit=4) or []
                        _add_raw(res)
                    except Exception:
                        pass
                for trk in account_tracks:
                    if trk.track_id not in seen_ids:
                        seen_ids.add(trk.track_id)
                        collected.append(trk)
            else:
                try:
                    home_items = self._client.get_home(limit=8) or []
                    for shelf in home_items:
                        if isinstance(shelf, dict):
                            _add_raw(shelf.get("contents"))
                except Exception as error:
                    youtube_auth_service.notify_possible_expiration(str(error))

        if len(collected) < 12:
            for q in ("hits populares hoy", "lofi chill beats", "pop latino exitos"):
                try:
                    res = self._client.search(q, filter="songs", limit=8) or []
                    _add_raw(res)
                except Exception:
                    pass
                if len(collected) >= 20:
                    break

        return collected

    @staticmethod
    def _interleave_by_artist(tracks: List[StreamingTrack], limit: int = 12) -> List[StreamingTrack]:
        """Evita que un solo artista domine seguidamente una sección (espaciado estilo Aideo)."""
        result: List[StreamingTrack] = []
        seen_ids = set()
        pool = []
        for trk in tracks:
            if trk.track_id not in seen_ids:
                seen_ids.add(trk.track_id)
                pool.append(trk)

        last_artist = ""
        while pool and len(result) < limit:
            picked_idx = 0
            for idx, cand in enumerate(pool):
                if cand.artist.casefold() != last_artist:
                    picked_idx = idx
                    break
            chosen = pool.pop(picked_idx)
            result.append(chosen)
            last_artist = chosen.artist.casefold()
        return result

    def get_home_sections(self, authenticated: bool = False) -> List[StreamingSection]:
        """Smart Music Discovery Hub (estilo Aideo) 100% personalizado si hay cuenta YouTube."""
        sections: List[StreamingSection] = []

        if authenticated and youtube_auth_service.is_oauth_authenticated():
            account_tracks, seed_artists = self._collect_account_playlist_tracks()
            oauth_info = (youtube_auth_service._session_data or {}).get("oauth") or {}
            channel_name = str(oauth_info.get("channel_name") or "").strip()

            known_ids = {t.track_id for t in account_tracks}
            unfamiliar_known_artist: List[StreamingTrack] = []
            discovery_pool: List[StreamingTrack] = []

            for art in seed_artists[:4]:
                for trk in self.search_tracks(f"{art} songs", limit=4):
                    if trk.track_id not in known_ids:
                        unfamiliar_known_artist.append(trk)
                for trk in self.search_tracks(f"{art} radio mix", limit=3):
                    if trk.track_id not in known_ids:
                        discovery_pool.append(trk)

            # 1. Supermix (60% familiar + 25% artistas conocidos + 15% descubrimiento)
            supermix_raw = (
                account_tracks[:7]
                + unfamiliar_known_artist[:3]
                + discovery_pool[:2]
            )
            supermix = self._interleave_by_artist(supermix_raw, limit=12)
            if supermix:
                sections.append(
                    StreamingSection(
                        section_id="supermix",
                        title="Supermix para ti",
                        subtitle=channel_name or "Mezcla inteligente de tu cuenta",
                        tracks=supermix,
                    )
                )

            # 2. Volver a escuchar (directo de tus playlists de YouTube)
            if account_tracks:
                sections.append(
                    StreamingSection(
                        section_id="listen_again",
                        title="Volver a escuchar",
                        subtitle="De tus playlists de YouTube",
                        tracks=self._interleave_by_artist(account_tracks, limit=12),
                    )
                )

            # 3. Discovery Mix (novedad relacionada con tus gustos)
            discovery = self._interleave_by_artist(discovery_pool + unfamiliar_known_artist, limit=12)
            if discovery:
                sections.append(
                    StreamingSection(
                        section_id="discovery_mix",
                        title="Discovery Mix",
                        subtitle=f"Descubrimientos basados en {', '.join(seed_artists[:3])}",
                        tracks=discovery,
                    )
                )

            # 4. Artist Spotlight (70% artista principal + 30% música relacionada)
            if seed_artists:
                top_artist = seed_artists[0]
                artist_main = self.search_tracks(top_artist, limit=8)
                artist_rel = self.search_tracks(f"similar to {top_artist}", limit=4)
                spotlight = self._interleave_by_artist(artist_main + artist_rel, limit=12)
                if spotlight:
                    sections.append(
                        StreamingSection(
                            section_id="artist_spotlight",
                            title=f"Destacado: {top_artist}",
                            subtitle="Artista principal y similares",
                            tracks=spotlight,
                        )
                    )

            if sections:
                return sections

        home_pool = self._collect_tracks_from_home(authenticated=authenticated)
        if home_pool:
            sections.append(
                StreamingSection(
                    section_id="recommended",
                    title=(
                        "Inicio recomendado para tu cuenta"
                        if (authenticated and youtube_auth_service.is_authenticated())
                        else "Inicio recomendado"
                    ),
                    subtitle="Selección personalizada" if authenticated else "Sugerencias destacadas",
                    tracks=home_pool[:12],
                )
            )

        mix_tracks = self.search_tracks("mix diario musica", limit=12)
        if mix_tracks:
            sections.append(
                StreamingSection(
                    section_id="mixes",
                    title="Mixes",
                    subtitle="Mezclas continuas sin anuncios",
                    tracks=mix_tracks,
                )
            )

        new_tracks = self.search_tracks("novedades musica 2026", limit=12)
        if new_tracks:
            sections.append(
                StreamingSection(
                    section_id="new_releases",
                    title="Novedades",
                    subtitle="Lanzamientos recientes",
                    tracks=new_tracks,
                )
            )

        trending_tracks = self.search_tracks("tendencias globales musica", limit=12)
        if trending_tracks:
            sections.append(
                StreamingSection(
                    section_id="trending",
                    title="Tendencias",
                    subtitle="Lo más escuchado ahora",
                    tracks=trending_tracks,
                )
            )

        mood_tracks = self.get_mood_or_genre_tracks("synthwave chill electronic", limit=12)
        if mood_tracks:
            sections.append(
                StreamingSection(
                    section_id="mood_genre",
                    title="Por género o estado de ánimo",
                    subtitle="Ambiente, electrónica, relajación y energía",
                    tracks=mood_tracks,
                )
            )

        return sections

    def search_tracks(self, query: str, limit: int = 20) -> List[StreamingTrack]:
        q = (query or "").strip()
        if not q:
            return []
        try:
            raw_results = self._client.search(q, filter="songs", limit=limit) or []
        except Exception as error:
            youtube_auth_service.notify_possible_expiration(str(error))
            raise RuntimeError(f"Error al buscar en YouTube Music: {error}") from error

        tracks: List[StreamingTrack] = []
        seen = set()
        for item in raw_results:
            trk = self._parse_song_item(item)
            if trk and trk.track_id not in seen:
                seen.add(trk.track_id)
                tracks.append(trk)
        return tracks

    def get_mood_or_genre_tracks(self, category: str, limit: int = 15) -> List[StreamingTrack]:
        return self.search_tracks(category, limit=limit)

    def get_radio_tracks(self, seed_track: StreamingTrack, limit: int = 20) -> List[StreamingTrack]:
        vid = seed_track.ytmusic_id or seed_track.track_id
        if not vid:
            return self.search_tracks(f"{seed_track.artist} {seed_track.title}", limit=limit)
        try:
            watch = self._client.get_watch_playlist(videoId=vid, radio=True, limit=limit) or {}
            tracks: List[StreamingTrack] = []
            seen = set()
            for item in watch.get("tracks") or []:
                trk = self._parse_song_item(item)
                if trk and trk.track_id not in seen:
                    seen.add(trk.track_id)
                    tracks.append(trk)
            return tracks or [seed_track]
        except Exception:
            return self.search_tracks(f"{seed_track.artist} radio", limit=limit)

    def resolve_stream_url(self, track: StreamingTrack, force_refresh: bool = False) -> str:
        target_url = track.url or f"https://music.youtube.com/watch?v={track.ytmusic_id or track.track_id}"
        return stream_resolver.resolve_audio_url(target_url, force_refresh=force_refresh)