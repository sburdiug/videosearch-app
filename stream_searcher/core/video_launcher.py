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

    vlc = _resolve_vlc_path()
    if vlc and _try_launch([vlc, f"--start-time={int(seconds)}", str(video_path)]):
        return LaunchResult(True, "Открыто через VLC")

    mpv = shutil.which("mpv")
    if mpv and _try_launch([mpv, f"--start={_format_for_mpv(seconds)}", str(video_path)]):
        return LaunchResult(True, "Открыто через mpv")

    ffplay = shutil.which("ffplay")
    if ffplay and _try_launch([ffplay, "-ss", str(max(0, int(seconds))), str(video_path)]):
        return LaunchResult(True, "Открыто через ffplay")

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


def _try_launch(command: list[str]) -> bool:
    try:
        subprocess.Popen(command)
    except OSError:
        return False
    return True


def _resolve_vlc_path() -> str | None:
    vlc = shutil.which("vlc")
    if vlc:
        return vlc

    if os.name != "nt":
        return None

    program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
    program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    candidates = [
        Path(program_files) / "VideoLAN" / "VLC" / "vlc.exe",
        Path(program_files_x86) / "VideoLAN" / "VLC" / "vlc.exe",
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return None
