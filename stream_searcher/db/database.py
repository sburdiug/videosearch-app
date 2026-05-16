from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from stream_searcher.settings import DB_PATH

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS videos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    file_path TEXT NOT NULL UNIQUE,
    audio_path TEXT,
    duration REAL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'local',
    source_url TEXT,
    external_id TEXT,
    channel_name TEXT,
    channel_id TEXT,
    thumbnail_url TEXT,
    download_status TEXT,
    downloaded_at TEXT
);

CREATE TABLE IF NOT EXISTS transcript_segments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id INTEGER NOT NULL,
    start_time REAL NOT NULL,
    end_time REAL NOT NULL,
    text TEXT NOT NULL,
    FOREIGN KEY(video_id) REFERENCES videos(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id INTEGER NOT NULL,
    time_offset REAL NOT NULL,
    username TEXT NOT NULL,
    message TEXT NOT NULL,
    raw_json TEXT,
    FOREIGN KEY(video_id) REFERENCES videos(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS search_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id INTEGER,
    query TEXT NOT NULL,
    mode TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(video_id) REFERENCES videos(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS external_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT NOT NULL,
    external_id TEXT,
    title TEXT NOT NULL,
    author TEXT,
    url TEXT NOT NULL,
    duration REAL,
    created_at TEXT NOT NULL,
    thumbnail_url TEXT,
    item_type TEXT,
    raw_json TEXT
);

CREATE TABLE IF NOT EXISTS downloads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id INTEGER,
    source_url TEXT NOT NULL,
    download_type TEXT NOT NULL,
    quality TEXT,
    status TEXT NOT NULL,
    progress REAL,
    error_message TEXT,
    created_at TEXT NOT NULL,
    finished_at TEXT,
    FOREIGN KEY(video_id) REFERENCES videos(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_transcript_video ON transcript_segments(video_id);
CREATE INDEX IF NOT EXISTS idx_chat_video ON chat_messages(video_id);
CREATE INDEX IF NOT EXISTS idx_transcript_text ON transcript_segments(text);
CREATE INDEX IF NOT EXISTS idx_chat_message ON chat_messages(message);
CREATE INDEX IF NOT EXISTS idx_downloads_video ON downloads(video_id);
"""


class Database:
    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.executescript(SCHEMA_SQL)
            self._run_migrations(conn)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON;")
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _run_migrations(self, conn: sqlite3.Connection) -> None:
        self._ensure_column(conn, "videos", "source_type", "TEXT NOT NULL DEFAULT 'local'")
        self._ensure_column(conn, "videos", "source_url", "TEXT")
        self._ensure_column(conn, "videos", "external_id", "TEXT")
        self._ensure_column(conn, "videos", "channel_name", "TEXT")
        self._ensure_column(conn, "videos", "channel_id", "TEXT")
        self._ensure_column(conn, "videos", "thumbnail_url", "TEXT")
        self._ensure_column(conn, "videos", "download_status", "TEXT")
        self._ensure_column(conn, "videos", "downloaded_at", "TEXT")
        self._ensure_column(conn, "chat_messages", "raw_json", "TEXT")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_videos_source_type ON videos(source_type)")

    @staticmethod
    def _ensure_column(
        conn: sqlite3.Connection,
        table: str,
        column: str,
        definition: str,
    ) -> None:
        existing_columns = {
            row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
        }
        if column in existing_columns:
            return
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
