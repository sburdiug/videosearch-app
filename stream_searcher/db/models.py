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


@dataclass(slots=True)
class SearchResult:
    source: str
    video_id: int
    video_title: str
    start_time: float
    end_time: float
    text: str
    username: str | None = None

