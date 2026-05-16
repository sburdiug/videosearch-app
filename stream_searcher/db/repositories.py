from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable

from stream_searcher.db.database import Database
from stream_searcher.db.models import ChatMessage, Download, TranscriptSegment, Video


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class VideoRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add_video(
        self,
        title: str,
        file_path: str,
        duration: float | None,
        *,
        source_type: str = "local",
        source_url: str | None = None,
        external_id: str | None = None,
        channel_name: str | None = None,
        channel_id: str | None = None,
        thumbnail_url: str | None = None,
        status: str = "added",
        download_status: str | None = None,
        downloaded_at: str | None = None,
    ) -> Video:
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
                INSERT INTO videos (
                    title,
                    file_path,
                    audio_path,
                    duration,
                    created_at,
                    status,
                    source_type,
                    source_url,
                    external_id,
                    channel_name,
                    channel_id,
                    thumbnail_url,
                    download_status,
                    downloaded_at
                )
                VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    title,
                    file_path,
                    duration,
                    created_at,
                    status,
                    source_type,
                    source_url,
                    external_id,
                    channel_name,
                    channel_id,
                    thumbnail_url,
                    download_status,
                    downloaded_at,
                ),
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

    def set_download_status(
        self,
        video_id: int,
        download_status: str,
        *,
        downloaded: bool = False,
    ) -> None:
        downloaded_at = utc_now_iso() if downloaded else None
        with self.db.connection() as conn:
            if downloaded:
                conn.execute(
                    """
                    UPDATE videos
                    SET download_status = ?, downloaded_at = ?
                    WHERE id = ?
                    """,
                    (download_status, downloaded_at, video_id),
                )
            else:
                conn.execute(
                    "UPDATE videos SET download_status = ? WHERE id = ?",
                    (download_status, video_id),
                )

    def delete_video(self, video_id: int) -> None:
        with self.db.connection() as conn:
            conn.execute("DELETE FROM videos WHERE id = ?", (video_id,))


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
        messages: Iterable[tuple[float, str, str] | tuple[float, str, str, str | None]],
    ) -> int:
        normalized: list[tuple[int, float, str, str, str | None]] = []
        for row in messages:
            if len(row) == 3:
                time_offset, username, message = row
                raw_json = None
            else:
                time_offset, username, message, raw_json = row

            message_text = str(message).strip()
            if not message_text:
                continue
            normalized.append(
                (
                    video_id,
                    float(time_offset),
                    str(username).strip() or "unknown",
                    message_text,
                    raw_json,
                )
            )

        with self.db.connection() as conn:
            conn.execute("DELETE FROM chat_messages WHERE video_id = ?", (video_id,))
            conn.executemany(
                """
                INSERT INTO chat_messages (video_id, time_offset, username, message, raw_json)
                VALUES (?, ?, ?, ?, ?)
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


class DownloadRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(
        self,
        *,
        source_url: str,
        download_type: str,
        quality: str | None,
        video_id: int | None = None,
    ) -> Download:
        with self.db.connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO downloads (
                    video_id,
                    source_url,
                    download_type,
                    quality,
                    status,
                    progress,
                    error_message,
                    created_at,
                    finished_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    video_id,
                    source_url,
                    download_type,
                    quality,
                    "pending",
                    0.0,
                    None,
                    utc_now_iso(),
                    None,
                ),
            )
            row = conn.execute(
                "SELECT * FROM downloads WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
            return _row_to_download(row)

    def update_status(
        self,
        download_id: int,
        status: str,
        *,
        progress: float | None = None,
        error_message: str | None = None,
        finished: bool = False,
        video_id: int | None = None,
    ) -> None:
        finished_at = utc_now_iso() if finished else None
        with self.db.connection() as conn:
            conn.execute(
                """
                UPDATE downloads
                SET
                    status = ?,
                    progress = COALESCE(?, progress),
                    error_message = ?,
                    finished_at = COALESCE(?, finished_at),
                    video_id = COALESCE(?, video_id)
                WHERE id = ?
                """,
                (status, progress, error_message, finished_at, video_id, download_id),
            )

    def list_recent(self, limit: int = 50) -> list[Download]:
        with self.db.connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM downloads
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [_row_to_download(row) for row in rows]


def _row_to_video(row: object) -> Video:
    return Video(
        id=row["id"],
        title=row["title"],
        file_path=row["file_path"],
        audio_path=row["audio_path"],
        duration=row["duration"],
        created_at=row["created_at"],
        status=row["status"],
        source_type=row["source_type"],
        source_url=row["source_url"],
        external_id=row["external_id"],
        channel_name=row["channel_name"],
        channel_id=row["channel_id"],
        thumbnail_url=row["thumbnail_url"],
        download_status=row["download_status"],
        downloaded_at=row["downloaded_at"],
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
        raw_json=row["raw_json"],
    )


def _row_to_download(row: object) -> Download:
    return Download(
        id=row["id"],
        video_id=row["video_id"],
        source_url=row["source_url"],
        download_type=row["download_type"],
        quality=row["quality"],
        status=row["status"],
        progress=row["progress"],
        error_message=row["error_message"],
        created_at=row["created_at"],
        finished_at=row["finished_at"],
    )
