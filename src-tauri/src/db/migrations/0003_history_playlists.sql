CREATE TABLE play_history(
  id INTEGER PRIMARY KEY,
  track_id TEXT NOT NULL,
  artist TEXT NOT NULL,
  track TEXT NOT NULL,
  played_at INTEGER NOT NULL
);
CREATE INDEX idx_history_track ON play_history(track_id);

CREATE TABLE stream_tracks(video_id TEXT PRIMARY KEY, track TEXT NOT NULL);
CREATE TABLE playlists(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  ytmusic_playlist_id TEXT UNIQUE,
  created_at INTEGER NOT NULL
);
CREATE TABLE playlist_items(
  playlist_id INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
  pos INTEGER NOT NULL,
  track_id TEXT NOT NULL,
  PRIMARY KEY(playlist_id, pos)
);
