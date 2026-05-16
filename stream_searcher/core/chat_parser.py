from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class ChatParseError(ValueError):
    """Raised when chat file cannot be parsed."""


@dataclass(slots=True)
class ParsedChatMessage:
    time_offset: float
    username: str
    message: str


TIME_KEYS = ("time_offset", "timestamp", "time", "offset")
USER_KEYS = ("username", "user", "author", "name")
MESSAGE_KEYS = ("message", "text", "content")

TXT_LINE_REGEX = re.compile(
    r"^\[?(?P<time>\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?)\]?\s*[- ]?\s*(?P<user>[^:]+):\s*(?P<message>.+)$"
)


def parse_chat_file(chat_path: Path) -> list[ParsedChatMessage]:
    suffix = chat_path.suffix.lower()
    if suffix == ".json":
        return _parse_json_chat(chat_path)
    if suffix == ".txt":
        return _parse_txt_chat(chat_path)
    raise ChatParseError(f"Unsupported chat extension: {suffix}")


def _parse_json_chat(chat_path: Path) -> list[ParsedChatMessage]:
    try:
        payload = json.loads(chat_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ChatParseError(f"Invalid JSON chat file: {exc}") from exc

    if isinstance(payload, dict):
        raw_messages = payload.get("messages")
    else:
        raw_messages = payload

    if not isinstance(raw_messages, list):
        raise ChatParseError("Chat JSON must be a list or contain a 'messages' list")

    parsed: list[ParsedChatMessage] = []
    missing_timestamps = 0
    for row in raw_messages:
        if not isinstance(row, dict):
            continue

        seconds = None
        for key in TIME_KEYS:
            if key in row:
                seconds = parse_time_offset(row[key])
                break

        if seconds is None:
            missing_timestamps += 1
            continue

        username = ""
        for key in USER_KEYS:
            if key in row:
                username = str(row[key])
                break

        message = ""
        for key in MESSAGE_KEYS:
            if key in row:
                message = str(row[key])
                break

        if message.strip():
            parsed.append(
                ParsedChatMessage(
                    time_offset=seconds,
                    username=username.strip() or "unknown",
                    message=message.strip(),
                )
            )

    if not parsed:
        if missing_timestamps:
            raise ChatParseError("Chat file has no valid timestamps in messages")
        raise ChatParseError("No valid chat messages found")
    return parsed


def _parse_txt_chat(chat_path: Path) -> list[ParsedChatMessage]:
    parsed: list[ParsedChatMessage] = []
    for line in chat_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        match = TXT_LINE_REGEX.match(stripped)
        if not match:
            continue
        seconds = parse_time_offset(match.group("time"))
        if seconds is None:
            continue
        parsed.append(
            ParsedChatMessage(
                time_offset=seconds,
                username=match.group("user").strip() or "unknown",
                message=match.group("message").strip(),
            )
        )

    if not parsed:
        raise ChatParseError("TXT chat must contain lines like [HH:MM:SS] user: message")
    return parsed


def parse_time_offset(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        if value < 0:
            return None
        return float(value)

    if not isinstance(value, str):
        return None

    candidate = value.strip()
    if not candidate:
        return None

    if candidate.isdigit():
        return float(candidate)

    parts = candidate.split(":")
    if len(parts) not in (2, 3):
        return None

    try:
        if len(parts) == 2:
            minutes = int(parts[0])
            seconds = float(parts[1])
            return minutes * 60 + seconds
        hours = int(parts[0])
        minutes = int(parts[1])
        seconds = float(parts[2])
        return hours * 3600 + minutes * 60 + seconds
    except ValueError:
        return None

