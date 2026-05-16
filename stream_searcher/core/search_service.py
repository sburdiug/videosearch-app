from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from stream_searcher.db.database import Database
from stream_searcher.db.models import SearchResult
from stream_searcher.db.repositories import SearchHistoryRepository


@dataclass(slots=True)
class ChatSearchStats:
    total_messages: int
    peak_minute_start: int | None
    peak_minute_count: int


class SearchService:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.history_repo = SearchHistoryRepository(db)

    def search(
        self,
        query: str,
        mode: str,
        video_id: int | None = None,
    ) -> list[SearchResult]:
        query = query.strip()
        if not query:
            return []

        like_pattern = f"%{query.lower()}%"
        results: list[SearchResult] = []
        if mode in ("speech", "both"):
            results.extend(self._search_speech(like_pattern, video_id))
        if mode in ("chat", "both"):
            results.extend(self._search_chat(like_pattern, video_id))

        results.sort(key=lambda row: (row.video_id, row.start_time, row.source))
        self.history_repo.add(query=query, mode=mode, video_id=video_id)
        return results

    def chat_stats(
        self,
        query: str,
        video_id: int | None = None,
    ) -> ChatSearchStats:
        query = query.strip()
        if not query:
            return ChatSearchStats(total_messages=0, peak_minute_start=None, peak_minute_count=0)

        like_pattern = f"%{query.lower()}%"
        with self.db.connection() as conn:
            if video_id is None:
                rows = conn.execute(
                    """
                    SELECT time_offset
                    FROM chat_messages
                    WHERE lower(message) LIKE ?
                    """,
                    (like_pattern,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT time_offset
                    FROM chat_messages
                    WHERE video_id = ? AND lower(message) LIKE ?
                    """,
                    (video_id, like_pattern),
                ).fetchall()

        total = len(rows)
        minute_buckets = Counter(int(float(row["time_offset"]) // 60) for row in rows)
        if not minute_buckets:
            return ChatSearchStats(total_messages=total, peak_minute_start=None, peak_minute_count=0)

        peak_minute, peak_count = minute_buckets.most_common(1)[0]
        return ChatSearchStats(
            total_messages=total,
            peak_minute_start=peak_minute * 60,
            peak_minute_count=peak_count,
        )

    def _search_speech(self, like_pattern: str, video_id: int | None) -> list[SearchResult]:
        with self.db.connection() as conn:
            if video_id is None:
                rows = conn.execute(
                    """
                    SELECT
                        ts.video_id AS video_id,
                        v.title AS video_title,
                        ts.start_time AS start_time,
                        ts.end_time AS end_time,
                        ts.text AS text
                    FROM transcript_segments ts
                    JOIN videos v ON v.id = ts.video_id
                    WHERE lower(ts.text) LIKE ?
                    ORDER BY ts.video_id, ts.start_time
                    """,
                    (like_pattern,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT
                        ts.video_id AS video_id,
                        v.title AS video_title,
                        ts.start_time AS start_time,
                        ts.end_time AS end_time,
                        ts.text AS text
                    FROM transcript_segments ts
                    JOIN videos v ON v.id = ts.video_id
                    WHERE ts.video_id = ? AND lower(ts.text) LIKE ?
                    ORDER BY ts.video_id, ts.start_time
                    """,
                    (video_id, like_pattern),
                ).fetchall()

        return [
            SearchResult(
                source="speech",
                video_id=row["video_id"],
                video_title=row["video_title"],
                start_time=float(row["start_time"]),
                end_time=float(row["end_time"]),
                text=row["text"],
            )
            for row in rows
        ]

    def _search_chat(self, like_pattern: str, video_id: int | None) -> list[SearchResult]:
        with self.db.connection() as conn:
            if video_id is None:
                rows = conn.execute(
                    """
                    SELECT
                        cm.video_id AS video_id,
                        v.title AS video_title,
                        cm.time_offset AS time_offset,
                        cm.username AS username,
                        cm.message AS message
                    FROM chat_messages cm
                    JOIN videos v ON v.id = cm.video_id
                    WHERE lower(cm.message) LIKE ?
                    ORDER BY cm.video_id, cm.time_offset
                    """,
                    (like_pattern,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT
                        cm.video_id AS video_id,
                        v.title AS video_title,
                        cm.time_offset AS time_offset,
                        cm.username AS username,
                        cm.message AS message
                    FROM chat_messages cm
                    JOIN videos v ON v.id = cm.video_id
                    WHERE cm.video_id = ? AND lower(cm.message) LIKE ?
                    ORDER BY cm.video_id, cm.time_offset
                    """,
                    (video_id, like_pattern),
                ).fetchall()

        return [
            SearchResult(
                source="chat",
                video_id=row["video_id"],
                video_title=row["video_title"],
                start_time=float(row["time_offset"]),
                end_time=float(row["time_offset"]),
                text=row["message"],
                username=row["username"],
            )
            for row in rows
        ]

