from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
VIDEOS_DIR = DATA_DIR / "videos"
AUDIO_DIR = DATA_DIR / "audio"
CHATS_DIR = DATA_DIR / "chats"
DB_PATH = DATA_DIR / "db.sqlite3"

SUPPORTED_VIDEO_EXTENSIONS = {".mp4", ".mkv", ".webm", ".mov"}
SUPPORTED_CHAT_EXTENSIONS = {".json", ".txt"}

AVAILABLE_MODEL_SIZES = ("tiny", "base", "small")
DEFAULT_MODEL_SIZE = "base"


def ensure_data_dirs() -> None:
    for directory in (DATA_DIR, VIDEOS_DIR, AUDIO_DIR, CHATS_DIR):
        directory.mkdir(parents=True, exist_ok=True)

