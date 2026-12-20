CREATE TABLE queue_state(id INTEGER PRIMARY KEY CHECK(id = 1), snapshot TEXT NOT NULL);
CREATE TABLE audio_cache(cache_key TEXT PRIMARY KEY, file TEXT NOT NULL, mime TEXT NOT NULL,
  size INTEGER NOT NULL, last_access INTEGER NOT NULL);
CREATE INDEX idx_cache_access ON audio_cache(last_access);
CREATE TABLE source_matches(query_key TEXT PRIMARY KEY, video_id TEXT NOT NULL, updated_at INTEGER NOT NULL);
