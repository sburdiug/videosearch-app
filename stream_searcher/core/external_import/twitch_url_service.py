from __future__ import annotations

import json
from urllib.parse import urlparse

from stream_searcher.core.external_import.models import ExternalMediaItem
from stream_searcher.core.external_import.yt_dlp_runner import YtDlpRunner


class TwitchUrlService:
    def __init__(self, yt_dlp_runner: YtDlpRunner) -> None:
        self.yt_dlp = yt_dlp_runner

    def resolve_url(self, url: str) -> ExternalMediaItem:
        payload = self.yt_dlp.get_info(url)
        item_type = _detect_twitch_item_type(url)
        return ExternalMediaItem(
            platform="twitch",
            item_type=item_type,
            external_id=str(payload.get("id") or ""),
            title=payload.get("title") or "Twitch media",
            url=payload.get("webpage_url") or url,
            author=payload.get("channel") or payload.get("uploader"),
            channel_id=payload.get("channel_id") or payload.get("uploader_id"),
            duration=_safe_float(payload.get("duration")),
            published_at=payload.get("upload_date") or payload.get("timestamp"),
            thumbnail_url=payload.get("thumbnail"),
            view_count=_safe_int(payload.get("view_count")),
            raw_json=json.dumps(payload, ensure_ascii=False),
        )


def _detect_twitch_item_type(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    path = parsed.path.lower()
    if "clips.twitch.tv" in host or "/clip/" in path:
        return "twitch_clip"
    return "twitch_vod"


def _safe_float(value: object) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _safe_int(value: object) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None

