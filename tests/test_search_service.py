from __future__ import annotations

from stream_searcher.core.search_service import SearchService
from stream_searcher.db.database import Database
from stream_searcher.db.repositories import ChatRepository, TranscriptRepository, VideoRepository


def build_db(tmp_path) -> Database:
    db = Database(tmp_path / "test.sqlite3")
    db.initialize()
    return db


def seed_sample_data(db: Database) -> int:
    videos = VideoRepository(db)
    transcript = TranscriptRepository(db)
    chat = ChatRepository(db)

    video = videos.add_video(
        title="sample",
        file_path="E:/samples/sample.mp4",
        duration=120.0,
    )
    transcript.replace_segments(
        video.id,
        [
            (10.0, 12.0, "hello world"),
            (30.0, 34.0, "something else"),
            (50.0, 54.0, "world appears again"),
        ],
    )
    chat.replace_messages(
        video.id,
        [
            (65.0, "alice", "world"),
            (66.0, "bob", "another world message"),
            (11.0, "eve", "random"),
        ],
    )
    return video.id


def test_search_by_speech(tmp_path) -> None:
    db = build_db(tmp_path)
    seed_sample_data(db)

    service = SearchService(db)
    results = service.search(query="world", mode="speech")

    assert len(results) == 2
    assert all(result.source == "speech" for result in results)


def test_search_by_chat(tmp_path) -> None:
    db = build_db(tmp_path)
    seed_sample_data(db)

    service = SearchService(db)
    results = service.search(query="world", mode="chat")

    assert len(results) == 2
    assert all(result.source == "chat" for result in results)
    assert results[0].username == "alice"


def test_search_both_and_stats(tmp_path) -> None:
    db = build_db(tmp_path)
    seed_sample_data(db)

    service = SearchService(db)
    results = service.search(query="world", mode="both")
    stats = service.chat_stats(query="world")

    assert len(results) == 4
    assert stats.total_messages == 2
    assert stats.peak_minute_start == 60
    assert stats.peak_minute_count == 2
