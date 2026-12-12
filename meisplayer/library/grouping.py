"""Agrupación de pistas por álbum y artista (lógica pura)."""

from dataclasses import dataclass, field
from typing import Dict, List, Sequence

from .tags import TrackInfo

UNKNOWN_ALBUM = ""
UNKNOWN_ARTIST = ""


def _norm(text: str) -> str:
    return (text or "").strip().casefold()


def track_sort_key(t: TrackInfo):
    return (t.track_no or 10_000, _norm(t.title))


@dataclass
class Album:
    title: str  # "" = sin álbum
    artist: str
    cover_key: str
    tracks: List[TrackInfo] = field(default_factory=list)

    @property
    def key(self):
        return (_norm(self.title), _norm(self.artist))


@dataclass
class Artist:
    name: str  # "" = desconocido
    cover_key: str
    albums: List[Album] = field(default_factory=list)

    @property
    def track_count(self) -> int:
        return sum(len(a.tracks) for a in self.albums)

    @property
    def tracks(self) -> List[TrackInfo]:
        out: List[TrackInfo] = []
        for a in self.albums:
            out.extend(a.tracks)
        return out


def group_albums(tracks: Sequence[TrackInfo]) -> List[Album]:
    groups: Dict[tuple, Album] = {}
    for t in tracks:
        artist = t.album_artist or t.artist
        key = (_norm(t.album), _norm(artist))
        album = groups.get(key)
        if album is None:
            album = groups[key] = Album(t.album, artist, t.cover_key)
        album.tracks.append(t)
    result = list(groups.values())
    for a in result:
        a.tracks.sort(key=track_sort_key)
    result.sort(key=lambda a: (_norm(a.title) == "", _norm(a.title), _norm(a.artist)))
    return result


def group_artists(tracks: Sequence[TrackInfo]) -> List[Artist]:
    artists: Dict[str, Artist] = {}
    for album in group_albums(tracks):
        key = _norm(album.artist)
        art = artists.get(key)
        if art is None:
            art = artists[key] = Artist(album.artist, album.cover_key)
        art.albums.append(album)
    result = list(artists.values())
    result.sort(key=lambda a: (_norm(a.name) == "", _norm(a.name)))
    return result


def filter_tracks(tracks: Sequence[TrackInfo], text: str) -> List[TrackInfo]:
    needle = _norm(text)
    if not needle:
        return list(tracks)
    return [
        t for t in tracks
        if needle in _norm(t.title) or needle in _norm(t.artist)
        or needle in _norm(t.album) or needle in _norm(t.album_artist)
    ]
