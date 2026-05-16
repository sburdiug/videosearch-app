from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from stream_searcher.settings import (
    CONFIG_PATH,
    DEFAULT_DOWNLOAD_MODE,
    DEFAULT_DOWNLOAD_QUALITY,
    DEFAULT_FFMPEG_PATH,
    DEFAULT_MODEL_SIZE,
    DEFAULT_YTDLP_PATH,
    DOWNLOADS_DIR,
    resolve_twitch_downloader_path,
)


@dataclass(slots=True)
class AppSettings:
    yt_dlp_path: str = DEFAULT_YTDLP_PATH
    twitch_downloader_path: str = resolve_twitch_downloader_path()
    ffmpeg_path: str = DEFAULT_FFMPEG_PATH
    download_folder: str = str(DOWNLOADS_DIR)
    default_download_quality: str = DEFAULT_DOWNLOAD_QUALITY
    default_download_mode: str = DEFAULT_DOWNLOAD_MODE
    twitch_client_id: str = ""
    twitch_client_secret: str = ""
    youtube_api_key: str = ""
    whisper_model: str = DEFAULT_MODEL_SIZE
    whisper_device: str = "auto"


class SettingsStore:
    def __init__(self, path: Path = CONFIG_PATH) -> None:
        self.path = Path(path)

    def load(self) -> AppSettings:
        if not self.path.exists():
            settings = AppSettings()
            self.save(settings)
            return settings

        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            settings = AppSettings()
            self.save(settings)
            return settings

        settings = AppSettings()
        for field in settings.__dataclass_fields__.keys():
            if field in raw:
                setattr(settings, field, raw[field])
        bundled_path = resolve_twitch_downloader_path()
        configured_path = (settings.twitch_downloader_path or "").strip()
        if (
            not configured_path
            or configured_path == "TwitchDownloaderCLI"
            or (configured_path != bundled_path and bundled_path.lower().endswith(".exe") and not Path(configured_path).exists())
        ):
            settings.twitch_downloader_path = resolve_twitch_downloader_path()
        return settings

    def save(self, settings: AppSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(asdict(settings), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
