from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


class TwitchChatParseError(ValueError):
    """Raised when Twitch chat JSON cannot be parsed."""


@dataclass(slots=True)
class ParsedTwitchChatMessage:
    time_offset: float
    username: str
    message: str
    raw_json: str


def parse_twitch_chat_json(chat_path: Path) -> list[ParsedTwitchChatMessage]:
    try:
        payload = json.loads(chat_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise TwitchChatParseError(f"Невалидный JSON чата: {exc}") from exc

    rows = _extract_rows(payload)
    parsed: list[ParsedTwitchChatMessage] = []

    for row in rows:
        if not isinstance(row, dict):
            continue
        offset = _extract_offset(row)
        if offset is None:
            continue
        username = _extract_username(row)
        message = _extract_message(row)
        if not message:
            continue
        parsed.append(
            ParsedTwitchChatMessage(
                time_offset=offset,
                username=username or "unknown",
                message=message,
                raw_json=json.dumps(row, ensure_ascii=False),
            )
        )

    if not parsed:
        raise TwitchChatParseError("Чат для этого VOD недоступен или не был скачан.")
    return parsed


def _extract_rows(payload: object) -> list[object]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("comments", "messages", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
    return []


def _extract_offset(row: dict) -> float | None:
    for key in (
        "content_offset_seconds",
        "contentOffsetSeconds",
        "time_in_seconds",
        "timeOffsetSeconds",
        "offset",
    ):
        value = row.get(key)
        if value is None:
            continue
        try:
            number = float(value)
            return number if number >= 0 else None
        except (TypeError, ValueError):
            continue
    return None


def _extract_username(row: dict) -> str:
    for key in ("username", "user", "author", "name"):
        value = row.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()

    commenter = row.get("commenter")
    if isinstance(commenter, dict):
        for key in ("display_name", "name", "login"):
            value = commenter.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return "unknown"


def _extract_message(row: dict) -> str:
    for key in ("message", "text", "content", "body"):
        value = row.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()

    message = row.get("message")
    if isinstance(message, dict):
        body = message.get("body")
        if isinstance(body, str) and body.strip():
            return body.strip()

        fragments = message.get("fragments")
        if isinstance(fragments, list):
            parts = []
            for fragment in fragments:
                if isinstance(fragment, dict):
                    text = fragment.get("text")
                    if isinstance(text, str):
                        parts.append(text)
            joined = "".join(parts).strip()
            if joined:
                return joined
    return ""

