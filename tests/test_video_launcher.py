from __future__ import annotations

from pathlib import Path

from stream_searcher.core import video_launcher


def test_open_video_uses_ffplay_when_vlc_mpv_absent(tmp_path, monkeypatch) -> None:
    video_file = tmp_path / "video.mp4"
    video_file.write_bytes(b"fake")

    launched: list[list[str]] = []

    monkeypatch.setattr(video_launcher, "_resolve_vlc_path", lambda: None)
    monkeypatch.setattr(
        video_launcher.shutil,
        "which",
        lambda name: "C:/tools/ffplay.exe" if name == "ffplay" else None,
    )
    monkeypatch.setattr(video_launcher, "_try_launch", lambda cmd: launched.append(cmd) or True)

    result = video_launcher.open_video_at(video_file, 125)

    assert result.success is True
    assert result.message == "Открыто через ffplay"
    assert launched
    assert launched[0][0].endswith("ffplay.exe")
    assert "-ss" in launched[0]
    assert "125" in launched[0]


def test_open_video_returns_error_when_file_missing(tmp_path) -> None:
    missing = tmp_path / "missing.mp4"
    result = video_launcher.open_video_at(missing, 10)
    assert result.success is False
    assert "Видео не найдено" in result.message

