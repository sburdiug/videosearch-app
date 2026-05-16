from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from stream_searcher.core.external_import.models import DownloadOptions, DownloadedMedia, ExternalMediaItem
from stream_searcher.core.external_import.twitch_downloader_runner import (
    TwitchDownloaderError,
    TwitchDownloaderRunner,
)
from stream_searcher.core.external_import.yt_dlp_runner import YtDlpRunner


def slugify_name(value: str, fallback: str = "media") -> str:
    candidate = re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_")
    return candidate[:120] or fallback


class ExternalDownloadService:
    def __init__(
        self,
        yt_dlp_runner: YtDlpRunner,
        twitch_downloader_runner: TwitchDownloaderRunner | None,
    ) -> None:
        self.yt_dlp = yt_dlp_runner
        self.twitch_runner = twitch_downloader_runner

    def download_direct_url(
        self,
        *,
        url: str,
        options: DownloadOptions,
        output_dir: Path,
        progress_callback: Callable[[float, str], None] | None = None,
    ) -> DownloadedMedia:
        info = self.yt_dlp.get_info(url)
        title = str(info.get("title") or "direct_media")
        basename = slugify_name(f"direct_{info.get('id') or title}", fallback="direct_media")
        file_path = self.yt_dlp.download(
            url=url,
            output_dir=output_dir,
            output_basename=basename,
            mode=options.mode,
            quality=options.quality,
            progress_callback=progress_callback,
        )
        return DownloadedMedia(
            file_path=str(file_path),
            title=title,
            duration=_safe_float(info.get("duration")),
            source_type="direct_url",
            source_url=url,
            external_id=str(info.get("id")) if info.get("id") else None,
            channel_name=info.get("uploader") or info.get("channel"),
            channel_id=info.get("uploader_id") or info.get("channel_id"),
            thumbnail_url=info.get("thumbnail"),
        )

    def download_youtube_item(
        self,
        *,
        item: ExternalMediaItem,
        options: DownloadOptions,
        output_dir: Path,
        progress_callback: Callable[[float, str], None] | None = None,
    ) -> DownloadedMedia:
        basename = slugify_name(f"yt_{item.external_id or item.title}", fallback="yt_media")
        file_path = self.yt_dlp.download(
            url=item.url,
            output_dir=output_dir,
            output_basename=basename,
            mode=options.mode,
            quality=options.quality,
            progress_callback=progress_callback,
        )
        return DownloadedMedia(
            file_path=str(file_path),
            title=item.title,
            duration=item.duration,
            source_type=item.item_type,
            source_url=item.url,
            external_id=item.external_id,
            channel_name=item.author,
            channel_id=item.channel_id,
            thumbnail_url=item.thumbnail_url,
        )

    def download_twitch_item(
        self,
        *,
        item: ExternalMediaItem,
        options: DownloadOptions,
        output_dir: Path,
        progress_callback: Callable[[float, str], None] | None = None,
    ) -> DownloadedMedia:
        basename = slugify_name(f"tw_{item.external_id or item.title}", fallback="twitch_media")

        file_path: Path
        if self.twitch_runner and item.item_type in {"twitch_vod", "twitch_clip"}:
            extension = ".m4a" if options.mode == "audio" else ".mp4"
            output_path = output_dir / f"{basename}{extension}"
            item_kind = "vod" if item.item_type == "twitch_vod" else "clip"
            try:
                file_path = self.twitch_runner.download_vod_or_clip(
                    item_id_or_url=item.external_id or item.url,
                    output_path=output_path,
                    quality=options.quality if options.mode != "audio" else None,
                    mode=options.mode,
                    item_type=item_kind,
                    progress_callback=progress_callback,
                )
            except TwitchDownloaderError:
                file_path = self.yt_dlp.download(
                    url=item.url,
                    output_dir=output_dir,
                    output_basename=basename,
                    mode=options.mode,
                    quality=options.quality,
                    progress_callback=progress_callback,
                )
        else:
            file_path = self.yt_dlp.download(
                url=item.url,
                output_dir=output_dir,
                output_basename=basename,
                mode=options.mode,
                quality=options.quality,
                progress_callback=progress_callback,
            )

        chat_path: str | None = None
        if options.download_chat and item.item_type == "twitch_vod":
            if not self.twitch_runner:
                raise TwitchDownloaderError("TwitchDownloader CLI не настроен для скачивания чата")
            chat_out = output_dir / f"{basename}_chat.json"
            chat_file = self.twitch_runner.download_chat_json(
                vod_id_or_url=item.external_id or item.url,
                output_path=chat_out,
                progress_callback=progress_callback,
            )
            chat_path = str(chat_file)

        return DownloadedMedia(
            file_path=str(file_path),
            title=item.title,
            duration=item.duration,
            source_type=item.item_type,
            source_url=item.url,
            external_id=item.external_id,
            channel_name=item.author,
            channel_id=item.channel_id,
            thumbnail_url=item.thumbnail_url,
            chat_path=chat_path,
        )


def _safe_float(value: object) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None
