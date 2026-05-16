from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class LaunchResult:
    success: bool
    message: str


def open_video_at(video_path: Path, seconds: float) -> LaunchResult:
    if not video_path.exists():
        return LaunchResult(False, f"Видео не найдено: {video_path}")

    seconds = max(0.0, float(seconds))
    vlc = shutil.which("vlc")
    if vlc:
        subprocess.Popen([vlc, f"--start-time={int(seconds)}", str(video_path)])
        return LaunchResult(True, "Открыто через VLC")

    mpv = shutil.which("mpv")
    if mpv:
        subprocess.Popen([mpv, f"--start={_format_for_mpv(seconds)}", str(video_path)])
        return LaunchResult(True, "Открыто через mpv")

    if os.name == "nt":
        os.startfile(str(video_path))  # type: ignore[attr-defined]
        return LaunchResult(
            True,
            "Открыто системным плеером без точного перехода по таймкоду",
        )

    return LaunchResult(False, "Не найден VLC/mpv и нет системного fallback")


def _format_for_mpv(seconds: float) -> str:
    whole = int(seconds)
    hours, rem = divmod(whole, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"

