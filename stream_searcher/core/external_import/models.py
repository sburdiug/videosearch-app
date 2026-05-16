from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class ExternalMediaItem:
    platform: str
    item_type: str
    external_id: str
    title: str
    url: str
    author: str | None = None
    channel_id: str | None = None
    duration: float | None = None
    published_at: str | None = None
    thumbnail_url: str | None = None
    view_count: int | None = None
    raw_json: str | None = None


@dataclass(slots=True)
class DownloadOptions:
    mode: str
    quality: str
    download_chat: bool = False


@dataclass(slots=True)
class DownloadedMedia:
    file_path: str
    title: str
    duration: float | None
    source_type: str
    source_url: str
    external_id: str | None
    channel_name: str | None
    channel_id: str | None
    thumbnail_url: str | None
    chat_path: str | None = None

