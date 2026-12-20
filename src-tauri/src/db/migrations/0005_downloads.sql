CREATE TABLE downloads (
    id INTEGER PRIMARY KEY,
    song TEXT NOT NULL,
    format TEXT NOT NULL,
    path TEXT NOT NULL,
    failed INTEGER NOT NULL,
    reason TEXT NOT NULL,
    date TEXT NOT NULL
);

CREATE TABLE download_batch (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    data TEXT NOT NULL
);
