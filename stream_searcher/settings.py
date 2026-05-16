from __future__ import annotations

import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    PROJECT_ROOT = Path(sys.executable).resolve().parent
else:
    PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
TOOLS_DIR = PROJECT_ROOT / "tools"
TWITCH_DOWNLOADER_DIR = TOOLS_DIR / "TwitchDownloaderCLI"
TWITCH_DOWNLOADER_EXE = TWITCH_DOWNLOADER_DIR / "TwitchDownloaderCLI.exe"
VIDEOS_DIR = DATA_DIR / "videos"
AUDIO_DIR = DATA_DIR / "audio"
CHATS_DIR = DATA_DIR / "chats"
DOWNLOADS_DIR = DATA_DIR / "downloads"
IMPORTS_DIR = DATA_DIR / "imports"
DB_PATH = DATA_DIR / "db.sqlite3"
CONFIG_PATH = DATA_DIR / "settings.json"

SUPPORTED_VIDEO_EXTENSIONS = {".mp4", ".mkv", ".webm", ".mov"}
SUPPORTED_CHAT_EXTENSIONS = {".json", ".txt"}

AVAILABLE_MODEL_SIZES = ("tiny", "base", "small")
DEFAULT_MODEL_SIZE = "base"
DEFAULT_DOWNLOAD_QUALITY = "360p"
DEFAULT_DOWNLOAD_MODE = "audio"

DEFAULT_FFMPEG_PATH = "ffmpeg"
DEFAULT_YTDLP_PATH = "yt-dlp"
DEFAULT_TWITCH_DOWNLOADER_PATH = "TwitchDownloaderCLI"


def ensure_data_dirs() -> None:
    for directory in (DATA_DIR, VIDEOS_DIR, AUDIO_DIR, CHATS_DIR, DOWNLOADS_DIR, IMPORTS_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def resolve_twitch_downloader_path() -> str:
    if TWITCH_DOWNLOADER_EXE.exists():
        return str(TWITCH_DOWNLOADER_EXE)
    return DEFAULT_TWITCH_DOWNLOADER_PATH
