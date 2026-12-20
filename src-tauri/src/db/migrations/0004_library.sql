CREATE TABLE folders(path TEXT PRIMARY KEY);
CREATE TABLE tracks(
  path TEXT PRIMARY KEY, folder TEXT NOT NULL, title TEXT NOT NULL, artist TEXT NOT NULL,
  album TEXT NOT NULL, album_artist TEXT NOT NULL, track_no INTEGER NOT NULL,
  duration_ms INTEGER NOT NULL, mtime INTEGER NOT NULL, cover_key TEXT NOT NULL
);
CREATE INDEX idx_tracks_folder ON tracks(folder);

-- Las listas y favoritos admiten canciones locales y remotas: se guarda la pista entera.
CREATE TABLE saved_tracks(id TEXT PRIMARY KEY, track TEXT NOT NULL);
INSERT INTO saved_tracks SELECT 'ytmusic:' || video_id, track FROM stream_tracks;
UPDATE playlist_items SET track_id = 'ytmusic:' || track_id;
DROP TABLE stream_tracks;

ALTER TABLE playlists ADD COLUMN system_kind TEXT;
ALTER TABLE playlists ADD COLUMN cover_path TEXT;
INSERT INTO playlists(name, created_at, system_kind) VALUES('Favoritos', unixepoch(), 'favorites');

-- Canciones quitadas a mano: el escáner no las vuelve a añadir.
CREATE TABLE excluded(path TEXT PRIMARY KEY, folder TEXT NOT NULL);
