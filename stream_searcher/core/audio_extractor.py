from __future__ import annotations

import subprocess
from pathlib import Path

from stream_searcher.settings import AUDIO_DIR


class AudioExtractionError(RuntimeError):
    """Raised when ffmpeg/ffprobe audio processing fails."""


class AudioExtractor:
    def __init__(self, ffmpeg_bin: str = "ffmpeg", ffprobe_bin: str = "ffprobe") -> None:
        self.ffmpeg_bin = ffmpeg_bin
        self.ffprobe_bin = ffprobe_bin

    def extract(self, video_path: Path, video_id: int) -> Path:
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        output_path = AUDIO_DIR / f"video_{video_id}.wav"

        cmd = [
            self.ffmpeg_bin,
            "-y",
            "-i",
            str(video_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(output_path),
        ]
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            stderr = completed.stderr.strip() or "Unknown ffmpeg error"
            raise AudioExtractionError(f"ffmpeg failed: {stderr}")

        return output_path

    def get_duration(self, video_path: Path) -> float | None:
        cmd = [
            self.ffprobe_bin,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(video_path),
        ]
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            return None

        raw = completed.stdout.strip()
        try:
            return float(raw)
        except ValueError:
            return None

