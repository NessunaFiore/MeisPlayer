-- What was last agreed with the other devices, kept only on this one.
CREATE TABLE sync_state(id INTEGER PRIMARY KEY CHECK(id = 1), state TEXT NOT NULL);
-- Songs the user skipped before they counted as heard.
CREATE TABLE skips(
  id INTEGER PRIMARY KEY,
  track_id TEXT NOT NULL,
  track TEXT NOT NULL,
  skipped_at INTEGER NOT NULL
);
-- Heard on another device: it counts for recommendations, not as something played here.
ALTER TABLE play_history ADD COLUMN received INTEGER NOT NULL DEFAULT 0;
