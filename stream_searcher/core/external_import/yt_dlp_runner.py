from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Callable
from pathlib import Path


class YtDlpError(RuntimeError):
    """Raised when yt-dlp command fails."""


class YtDlpRunner:
    def __init__(self, binary_path: str = "yt-dlp") -> None:
        self.binary_path = binary_path

    def get_info(
        self,
        url: str,
        *,
        flat_playlist: bool = False,
        playlist_end: int | None = None,
    ) -> dict:
        cmd = [
            self.binary_path,
            "--dump-single-json",
            "--skip-download",
            "--no-warnings",
        ]
        if flat_playlist:
            cmd.append("--flat-playlist")
        if playlist_end is not None:
            cmd.extend(["--playlist-end", str(playlist_end)])
        cmd.append(url)

        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
        )
        if completed.returncode != 0:
            raise YtDlpError(_format_error("yt-dlp metadata failed", completed))

        output = completed.stdout.strip()
        if not output:
            raise YtDlpError("yt-dlp returned empty metadata output")

        try:
            return json.loads(output)
        except json.JSONDecodeError as exc:
            raise YtDlpError(f"yt-dlp metadata is not valid JSON: {exc}") from exc

    def download(
        self,
        *,
        url: str,
        output_dir: Path,
        output_basename: str,
        mode: str,
        quality: str,
        progress_callback: Callable[[float, str], None] | None = None,
    ) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        output_template = output_dir / f"{output_basename}.%(ext)s"

        cmd = [
            self.binary_path,
            "--no-playlist",
            "--no-warnings",
            "--newline",
            "--restrict-filenames",
            "--merge-output-format",
            "mp4",
            "-o",
            str(output_template),
        ]

        if mode == "audio":
            cmd.extend(
                [
                    "-f",
                    "bestaudio/best",
                    "-x",
                    "--audio-format",
                    "mp3",
                ]
            )
        else:
            cmd.extend(["-f", self._build_video_format(quality)])
        cmd.append(url)

        if progress_callback is not None:
            progress_callback(0.0, "Запуск yt-dlp...")
        completed = _run_streaming(
            cmd=cmd,
            error_prefix="yt-dlp download failed",
            progress_callback=progress_callback,
        )

        result_path = self._find_output_file(output_dir, output_basename)
        if result_path is None:
            raise YtDlpError("yt-dlp finished but output file was not found")
        if progress_callback is not None:
            progress_callback(100.0, "Загрузка завершена")
        return result_path

    @staticmethod
    def _build_video_format(quality: str) -> str:
        normalized = quality.lower().strip()
        if normalized in {"low", "worst"}:
            return "worst[ext=mp4]/worst"
        if normalized == "360p":
            return "bestvideo[height<=360]+bestaudio/best[height<=360]/best"
        if normalized == "480p":
            return "bestvideo[height<=480]+bestaudio/best[height<=480]/best"
        return "bestvideo+bestaudio/best"

    @staticmethod
    def _find_output_file(output_dir: Path, output_basename: str) -> Path | None:
        candidates = []
        for path in output_dir.glob(f"{output_basename}*"):
            if not path.is_file():
                continue
            if path.suffix.lower() in {".part", ".ytdl", ".info.json", ".description", ".jpg", ".jpeg", ".png", ".webp"}:
                continue
            candidates.append(path)
        if not candidates:
            return None
        return max(candidates, key=lambda p: p.stat().st_mtime)


def _format_error(prefix: str, result: subprocess.CompletedProcess[str]) -> str:
    stderr = (result.stderr or "").strip()
    stdout = (result.stdout or "").strip()
    details = stderr or stdout or f"exit code {result.returncode}"
    return f"{prefix}: {details}"


def _run_streaming(
    *,
    cmd: list[str],
    error_prefix: str,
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
    output_lines: list[str] = []
    last_percent = -1.0

    if process.stdout is not None:
        for raw_line in process.stdout:
            line = raw_line.strip()
            output_lines.append(line)
            if progress_callback is None:
                continue
            percent = _parse_percent_from_yt_dlp_line(line)
            if percent is not None and percent >= last_percent:
                last_percent = percent
                progress_callback(percent, line)

    return_code = process.wait()
    output_text = "\n".join(output_lines)
    completed = subprocess.CompletedProcess(
        args=cmd,
        returncode=return_code,
        stdout=output_text,
        stderr="",
    )
    if return_code != 0:
        raise YtDlpError(_format_error(error_prefix, completed))
    return completed


_PERCENT_RE = re.compile(r"\[download\]\s+(\d+(?:\.\d+)?)%")


def _parse_percent_from_yt_dlp_line(line: str) -> float | None:
    match = _PERCENT_RE.search(line)
    if not match:
        return None
    try:
        value = float(match.group(1))
    except ValueError:
        return None
    return max(0.0, min(100.0, value))
