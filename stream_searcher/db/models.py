from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class Video:
    id: int
    title: str
    file_path: str
    audio_path: str | None
    duration: float | None
    created_at: str
    status: str
    source_type: str
    source_url: str | None
    external_id: str | None
    channel_name: str | None
    channel_id: str | None
    thumbnail_url: str | None
    download_status: str | None
    downloaded_at: str | None


@dataclass(slots=True)
class TranscriptSegment:
    id: int
    video_id: int
    start_time: float
    end_time: float
    text: str


@dataclass(slots=True)
class ChatMessage:
    id: int
    video_id: int
    time_offset: float
    username: str
    message: str
    raw_json: str | None


@dataclass(slots=True)
class Download:
    id: int
    video_id: int | None
    source_url: str
    download_type: str
    quality: str | None
    status: str
    progress: float | None
    error_message: str | None
    created_at: str
    finished_at: str | None


@dataclass(slots=True)
class SearchResult:
    source: str
    video_id: int
    video_title: str
    start_time: float
    end_time: float
    text: str
    username: str | None = None
