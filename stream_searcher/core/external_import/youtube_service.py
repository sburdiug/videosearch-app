from __future__ import annotations

import json
from datetime import datetime
from urllib.parse import urlparse

from stream_searcher.core.external_import.models import ExternalMediaItem
from stream_searcher.core.external_import.yt_dlp_runner import YtDlpRunner


class YouTubeService:
    def __init__(self, yt_dlp_runner: YtDlpRunner) -> None:
        self.yt_dlp = yt_dlp_runner

    def resolve_video(self, url: str) -> ExternalMediaItem:
        payload = self.yt_dlp.get_info(url)
        if payload.get("_type") == "playlist":
            first = (payload.get("entries") or [None])[0]
            if isinstance(first, dict):
                payload = first
        return self._map_entry(payload, platform="youtube")

    def search_by_channel(self, query: str, limit: int = 30) -> list[ExternalMediaItem]:
        target = _normalize_youtube_channel_query(query, limit=limit)
        is_channel_listing = target.startswith("https://")
        payload = self.yt_dlp.get_info(
            target,
            flat_playlist=is_channel_listing,
            playlist_end=limit if is_channel_listing else None,
        )
        entries = payload.get("entries", [])
        if not isinstance(entries, list):
            return []

        results: list[ExternalMediaItem] = []
        for row in entries:
            if not isinstance(row, dict):
                continue
            item = self._map_entry(row, platform="youtube")
            if not item.url and row.get("id"):
                item.url = f"https://www.youtube.com/watch?v={row['id']}"
            results.append(item)
            if len(results) >= limit:
                break
        return results

    def _map_entry(self, row: dict, *, platform: str) -> ExternalMediaItem:
        webpage_url = row.get("webpage_url") or row.get("url") or ""
        if webpage_url.startswith("/watch"):
            webpage_url = f"https://www.youtube.com{webpage_url}"
        if row.get("id") and not webpage_url:
            webpage_url = f"https://www.youtube.com/watch?v={row['id']}"

        item_type = "youtube_short" if "/shorts/" in webpage_url else "youtube_video"
        thumbnail = row.get("thumbnail")
        if not thumbnail:
            thumbs = row.get("thumbnails")
            if isinstance(thumbs, list) and thumbs:
                thumbnail = thumbs[-1].get("url")

        upload_date = _normalize_upload_date(row.get("upload_date"))
        return ExternalMediaItem(
            platform=platform,
            item_type=item_type,
            external_id=str(row.get("id") or ""),
            title=row.get("title") or "Untitled",
            url=webpage_url,
            author=row.get("channel") or row.get("uploader"),
            channel_id=row.get("channel_id") or row.get("uploader_id"),
            duration=_safe_float(row.get("duration")),
            published_at=upload_date or row.get("timestamp"),
            thumbnail_url=thumbnail,
            view_count=_safe_int(row.get("view_count")),
            raw_json=json.dumps(row, ensure_ascii=False),
        )


def _normalize_youtube_channel_query(query: str, *, limit: int) -> str:
    value = query.strip()
    if not value:
        return f"ytsearch{limit}:"
    if value.startswith("http://") or value.startswith("https://"):
        parsed = urlparse(value)
        if "youtube.com" in parsed.netloc or "youtu.be" in parsed.netloc:
            if "/watch" in parsed.path or "youtu.be" in parsed.netloc:
                return value
            if not parsed.path.endswith("/videos"):
                path = parsed.path.rstrip("/")
                return f"{parsed.scheme}://{parsed.netloc}{path}/videos"
        return value
    if value.startswith("@"):
        return f"https://www.youtube.com/{value}/videos"
    return f"ytsearch{limit}:{value}"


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


def _normalize_upload_date(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.strptime(value, "%Y%m%d")
    except ValueError:
        return None
    return dt.date().isoformat()

