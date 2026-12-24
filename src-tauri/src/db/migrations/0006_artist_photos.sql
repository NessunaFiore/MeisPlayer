-- Foto de cada artista de la biblioteca. `file` vacío: se buscó y no hay (se reintenta más adelante).
CREATE TABLE artist_photos(name TEXT PRIMARY KEY, file TEXT, checked_at INTEGER NOT NULL);
