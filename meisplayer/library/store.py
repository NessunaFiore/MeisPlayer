"""Persistencia local en SQLite (%APPDATA%\\MeisPlayer\\library.db).

Guarda: carpetas vigiladas, pistas indexadas, playlists y ajustes (kv).
Sin telemetría: todo queda en la máquina del usuario. Conexión corta por operación
(segura entre hilos)."""

import json
import os
import sqlite3
from contextlib import closing
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from meisplayer.core.paths import library_db_path
from .tags import TrackInfo

_SCHEMA = """
CREATE TABLE IF NOT EXISTS folders(path TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS tracks(
  path TEXT PRIMARY KEY, folder TEXT NOT NULL DEFAULT '',
  title TEXT, artist TEXT, album TEXT, album_artist TEXT,
  track_no INTEGER DEFAULT 0, duration REAL DEFAULT 0, mtime REAL DEFAULT 0,
  cover_key TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_tracks_folder ON tracks(folder);
CREATE TABLE IF NOT EXISTS playlists(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE COLLATE NOCASE
);
CREATE TABLE IF NOT EXISTS playlist_tracks(
  playlist_id INTEGER NOT NULL, pos INTEGER NOT NULL, path TEXT NOT NULL,
  PRIMARY KEY(playlist_id, pos)
);
CREATE TABLE IF NOT EXISTS kv(key TEXT PRIMARY KEY, value TEXT);
"""

_COLS = "path,title,artist,album,album_artist,track_no,duration,mtime,cover_key"


def _norm_path(p: str) -> str:
    return os.path.normpath(p)


class LibraryStore:
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or library_db_path()
        with self._conn() as c:
            c.executescript(_SCHEMA)

    def _conn(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        return _Ctx(conn)

    # ---- carpetas ----
    def add_folder(self, path: str) -> None:
        with self._conn() as c:
            c.execute("INSERT OR IGNORE INTO folders(path) VALUES(?)", (_norm_path(path),))

    def remove_folder(self, path: str) -> None:
        """Quita la carpeta y sus pistas de la biblioteca (no borra archivos)."""
        p = _norm_path(path)
        with self._conn() as c:
            c.execute("DELETE FROM folders WHERE path=?", (p,))
            c.execute("DELETE FROM tracks WHERE folder=?", (p,))

    def folders(self) -> List[str]:
        with self._conn() as c:
            return [r[0] for r in c.execute("SELECT path FROM folders ORDER BY path")]

    # ---- pistas ----
    def upsert_tracks(self, tracks: Iterable[TrackInfo], folder: str = "") -> None:
        folder = _norm_path(folder) if folder else ""
        rows = [
            (_norm_path(t.path), folder, t.title, t.artist, t.album, t.album_artist,
             t.track_no, t.duration_s, t.mtime, t.cover_key)
            for t in tracks
        ]
        with self._conn() as c:
            c.executemany(
                "INSERT OR REPLACE INTO tracks(path,folder,title,artist,album,album_artist,"
                "track_no,duration,mtime,cover_key) VALUES(?,?,?,?,?,?,?,?,?,?)", rows)

    def known_mtimes(self, folder: str = "") -> Dict[str, float]:
        folder = _norm_path(folder) if folder else ""
        with self._conn() as c:
            return {r[0]: r[1] for r in c.execute(
                "SELECT path, mtime FROM tracks WHERE folder=?", (folder,))}

    def delete_tracks(self, paths: Sequence[str]) -> None:
        with self._conn() as c:
            c.executemany("DELETE FROM tracks WHERE path=?", [(_norm_path(p),) for p in paths])

    def all_tracks(self) -> List[TrackInfo]:
        with self._conn() as c:
            rows = c.execute(f"SELECT {_COLS} FROM tracks").fetchall()
        return [TrackInfo(path=r[0], title=r[1] or "", artist=r[2] or "", album=r[3] or "",
                          album_artist=r[4] or "", track_no=r[5] or 0, duration_s=r[6] or 0.0,
                          mtime=r[7] or 0.0, cover_key=r[8] or "") for r in rows]

    def tracks_by_paths(self, paths: Sequence[str]) -> List[TrackInfo]:
        wanted = {_norm_path(p): i for i, p in enumerate(paths)}
        found = [t for t in self.all_tracks() if _norm_path(t.path) in wanted]
        found.sort(key=lambda t: wanted[_norm_path(t.path)])
        return found

    # ---- playlists ----
    def create_playlist(self, name: str) -> int:
        name = name.strip()
        if not name:
            raise ValueError("nombre vacío")
        with self._conn() as c:
            cur = c.execute("INSERT INTO playlists(name) VALUES(?)", (name,))
            return int(cur.lastrowid)

    def rename_playlist(self, pid: int, name: str) -> None:
        with self._conn() as c:
            c.execute("UPDATE playlists SET name=? WHERE id=?", (name.strip(), pid))

    def delete_playlist(self, pid: int) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM playlists WHERE id=?", (pid,))
            c.execute("DELETE FROM playlist_tracks WHERE playlist_id=?", (pid,))

    def playlists(self) -> List[Tuple[int, str, int]]:
        with self._conn() as c:
            return [tuple(r) for r in c.execute(
                "SELECT p.id, p.name, COUNT(t.path) FROM playlists p "
                "LEFT JOIN playlist_tracks t ON t.playlist_id=p.id "
                "GROUP BY p.id ORDER BY p.name COLLATE NOCASE")]

    def playlist_paths(self, pid: int) -> List[str]:
        with self._conn() as c:
            return [r[0] for r in c.execute(
                "SELECT path FROM playlist_tracks WHERE playlist_id=? ORDER BY pos", (pid,))]

    def playlist_add(self, pid: int, paths: Sequence[str]) -> int:
        """Añade pistas (permite repetidas si el usuario lo pide; aquí omite duplicados)."""
        existing = set(self.playlist_paths(pid))
        new = [_norm_path(p) for p in paths if _norm_path(p) not in existing]
        with self._conn() as c:
            start = c.execute("SELECT COALESCE(MAX(pos)+1,0) FROM playlist_tracks WHERE playlist_id=?",
                              (pid,)).fetchone()[0]
            c.executemany("INSERT INTO playlist_tracks(playlist_id,pos,path) VALUES(?,?,?)",
                          [(pid, start + i, p) for i, p in enumerate(new)])
        return len(new)

    def playlist_remove(self, pid: int, paths: Sequence[str]) -> None:
        drop = {_norm_path(p) for p in paths}
        keep = [p for p in self.playlist_paths(pid) if p not in drop]
        self._playlist_replace(pid, keep)

    def playlist_set_order(self, pid: int, paths: Sequence[str]) -> None:
        self._playlist_replace(pid, [_norm_path(p) for p in paths])

    def _playlist_replace(self, pid: int, paths: List[str]) -> None:
        with self._conn() as c:
            c.execute("DELETE FROM playlist_tracks WHERE playlist_id=?", (pid,))
            c.executemany("INSERT INTO playlist_tracks(playlist_id,pos,path) VALUES(?,?,?)",
                          [(pid, i, p) for i, p in enumerate(paths)])

    # ---- ajustes ----
    def get(self, key: str, default=None):
        with self._conn() as c:
            row = c.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row[0])
        except (ValueError, TypeError):
            return default

    def set(self, key: str, value) -> None:
        with self._conn() as c:
            c.execute("INSERT OR REPLACE INTO kv(key,value) VALUES(?,?)", (key, json.dumps(value)))


class _Ctx:
    """Context manager: commit + close siempre (en Windows evita archivos bloqueados)."""

    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self.conn

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type is None:
                self.conn.commit()
            else:
                self.conn.rollback()
        finally:
            self.conn.close()
        return False
