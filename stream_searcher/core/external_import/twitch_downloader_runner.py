from __future__ import annotations

import re
import subprocess
from collections.abc import Callable
from pathlib import Path


class TwitchDownloaderError(RuntimeError):
    """Raised when TwitchDownloader CLI command fails."""


class TwitchDownloaderRunner:
    def __init__(self, binary_path: str = "TwitchDownloaderCLI", ffmpeg_path: str = "ffmpeg") -> None:
        self.binary_path = binary_path
        self.ffmpeg_path = ffmpeg_path

    def download_vod_or_clip(
        self,
        *,
        item_id_or_url: str,
        output_path: Path,
        quality: str | None = None,
        mode: str = "video",
        item_type: str = "vod",
        progress_callback: Callable[[float, str], None] | None = None,
    ) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        command_mode = "videodownload" if item_type == "vod" else "clipdownload"

        if mode == "audio" and output_path.suffix.lower() != ".m4a":
            output_path = output_path.with_suffix(".m4a")
        if mode != "audio" and output_path.suffix.lower() != ".mp4":
            output_path = output_path.with_suffix(".mp4")

        cmd = [
            self.binary_path,
            command_mode,
            "--id",
            item_id_or_url,
            "--output",
            str(output_path),
            "--collision",
            "Overwrite",
            "--ffmpeg-path",
            self.ffmpeg_path,
        ]
        if quality:
            cmd.extend(["--quality", quality])

        legacy_mode = "VideoDownload" if item_type == "vod" else "ClipDownload"
        fallback_cmd = [
            self.binary_path,
            "-m",
            legacy_mode,
            "-u",
            item_id_or_url,
            "-o",
            str(output_path),
        ]
        if quality:
            fallback_cmd.extend(["-q", quality])

        self._run_with_fallback(
            commands=[cmd, fallback_cmd],
            error_prefix="TwitchDownloader download failed",
            progress_callback=progress_callback,
        )
        if not output_path.exists():
            raise TwitchDownloaderError("TwitchDownloader finished but file was not created")
        return output_path

    def download_chat_json(
        self,
        *,
        vod_id_or_url: str,
        output_path: Path,
        progress_callback: Callable[[float, str], None] | None = None,
    ) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        if output_path.suffix.lower() != ".json":
            output_path = output_path.with_suffix(".json")

        cmd = [
            self.binary_path,
            "chatdownload",
            "--id",
            vod_id_or_url,
            "--output",
            str(output_path),
            "--collision",
            "Overwrite",
        ]
        fallback_cmd = [
            self.binary_path,
            "-m",
            "ChatDownload",
            "-u",
            vod_id_or_url,
            "-o",
            str(output_path),
        ]
        self._run_with_fallback(
            commands=[cmd, fallback_cmd],
            error_prefix="TwitchDownloader chat download failed",
            progress_callback=progress_callback,
        )
        if not output_path.exists():
            raise TwitchDownloaderError("Twitch chat JSON was not created")
        return output_path

    @staticmethod
    def _run_with_fallback(
        *,
        commands: list[list[str]],
        error_prefix: str,
        progress_callback: Callable[[float, str], None] | None = None,
    ) -> None:
        errors: list[str] = []
        for cmd in commands:
            completed = _run_streaming(
                cmd,
                progress_callback=progress_callback,
            )
            if completed.returncode == 0:
                return
            errors.append(_format_error(error_prefix, completed))
        joined = " | ".join(errors) if errors else "unknown failure"
        raise TwitchDownloaderError(joined)


def _format_error(prefix: str, result: subprocess.CompletedProcess[str]) -> str:
    stderr = (result.stderr or "").strip()
    stdout = (result.stdout or "").strip()
    details = stderr or stdout or f"exit code {result.returncode}"
    return f"{prefix}: {details}"


def _run_streaming(
    cmd: list[str],
    *,
    progress_callback: Callable[[float, str], None] | None,
) -> subprocess.CompletedProcess[str]:
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    lines: list[str] = []
    last_percent = -1.0
    if process.stdout is not None:
        for raw_line in process.stdout:
            line = raw_line.strip()
            lines.append(line)
            if progress_callback is None:
                continue
            percent = _parse_percent(line)
            if percent is None:
                continue
            if percent >= last_percent:
                last_percent = percent
                progress_callback(percent, line)

    code = process.wait()
    output_text = "\n".join(lines)
    return subprocess.CompletedProcess(
        args=cmd,
        returncode=code,
        stdout=output_text,
        stderr="",
    )


_GENERIC_PERCENT_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)%")


def _parse_percent(line: str) -> float | None:
    match = _GENERIC_PERCENT_RE.search(line)
    if not match:
        return None
    try:
        value = float(match.group(1))
    except ValueError:
        return None
    return max(0.0, min(100.0, value))
