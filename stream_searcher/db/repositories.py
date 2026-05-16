from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable

from stream_searcher.db.database import Database
from stream_searcher.db.models import ChatMessage, TranscriptSegment, Video


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class VideoRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add_video(self, title: str, file_path: str, duration: float | None) -> Video:
        with self.db.connection() as conn:
            existing = conn.execute(
                "SELECT * FROM videos WHERE file_path = ?",
                (file_path,),
            ).fetchone()
            if existing:
                return _row_to_video(existing)

            created_at = utc_now_iso()
            cursor = conn.execute(
                """
                INSERT INTO videos (title, file_path, audio_path, duration, created_at, status)
                VALUES (?, ?, NULL, ?, ?, ?)
                """,
                (title, file_path, duration, created_at, "added"),
            )
            row = conn.execute(
                "SELECT * FROM videos WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
            return _row_to_video(row)

    def list_videos(self) -> list[Video]:
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM videos ORDER BY created_at DESC, id DESC"
            ).fetchall()
            return [_row_to_video(row) for row in rows]

    def get_video(self, video_id: int) -> Video | None:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT * FROM videos WHERE id = ?",
                (video_id,),
            ).fetchone()
            return _row_to_video(row) if row else None

    def update_status(self, video_id: int, status: str) -> None:
        with self.db.connection() as conn:
            conn.execute(
                "UPDATE videos SET status = ? WHERE id = ?",
                (status, video_id),
            )

    def set_audio_path(self, video_id: int, audio_path: str) -> None:
        with self.db.connection() as conn:
            conn.execute(
                "UPDATE videos SET audio_path = ? WHERE id = ?",
                (audio_path, video_id),
            )


class TranscriptRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def has_segments(self, video_id: int) -> bool:
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM transcript_segments WHERE video_id = ? LIMIT 1",
                (video_id,),
            ).fetchone()
            return row is not None

    def replace_segments(self, video_id: int, segments: Iterable[tuple[float, float, str]]) -> None:
        with self.db.connection() as conn:
            conn.execute("DELETE FROM transcript_segments WHERE video_id = ?", (video_id,))
            conn.executemany(
                """
                INSERT INTO transcript_segments (video_id, start_time, end_time, text)
                VALUES (?, ?, ?, ?)
                """,
                [
                    (video_id, start_time, end_time, text.strip())
                    for start_time, end_time, text in segments
                    if text.strip()
                ],
            )

    def list_segments(self, video_id: int) -> list[TranscriptSegment]:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM transcript_segments
                WHERE video_id = ?
                ORDER BY start_time ASC
                """,
                (video_id,),
            ).fetchall()
            return [_row_to_segment(row) for row in rows]


class ChatRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def replace_messages(
        self,
        video_id: int,
        messages: Iterable[tuple[float, str, str]],
    ) -> int:
        normalized = [
            (video_id, time_offset, username.strip() or "unknown", message.strip())
            for time_offset, username, message in messages
            if message.strip()
        ]
        with self.db.connection() as conn:
            conn.execute("DELETE FROM chat_messages WHERE video_id = ?", (video_id,))
            conn.executemany(
                """
                INSERT INTO chat_messages (video_id, time_offset, username, message)
                VALUES (?, ?, ?, ?)
                """,
                normalized,
            )
        return len(normalized)

    def list_messages(self, video_id: int) -> list[ChatMessage]:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM chat_messages
                WHERE video_id = ?
                ORDER BY time_offset ASC
                """,
                (video_id,),
            ).fetchall()
            return [_row_to_message(row) for row in rows]


class SearchHistoryRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add(self, query: str, mode: str, video_id: int | None = None) -> None:
        with self.db.connection() as conn:
            conn.execute(
                """
                INSERT INTO search_history (video_id, query, mode, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (video_id, query, mode, utc_now_iso()),
            )


def _row_to_video(row: object) -> Video:
    return Video(
        id=row["id"],
        title=row["title"],
        file_path=row["file_path"],
        audio_path=row["audio_path"],
        duration=row["duration"],
        created_at=row["created_at"],
        status=row["status"],
    )


def _row_to_segment(row: object) -> TranscriptSegment:
    return TranscriptSegment(
        id=row["id"],
        video_id=row["video_id"],
        start_time=float(row["start_time"]),
        end_time=float(row["end_time"]),
        text=row["text"],
    )


def _row_to_message(row: object) -> ChatMessage:
    return ChatMessage(
        id=row["id"],
        video_id=row["video_id"],
        time_offset=float(row["time_offset"]),
        username=row["username"],
        message=row["message"],
    )

