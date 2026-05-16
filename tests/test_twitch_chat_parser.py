from __future__ import annotations

import json

import pytest

from stream_searcher.core.external_import.twitch_chat_parser import (
    TwitchChatParseError,
    parse_twitch_chat_json,
)


def test_parse_twitch_chat_json_with_comments(tmp_path) -> None:
    payload = {
        "comments": [
            {
                "content_offset_seconds": 12.5,
                "commenter": {"display_name": "alice"},
                "message": {"body": "hello"},
            },
            {
                "content_offset_seconds": 15,
                "commenter": {"name": "bob"},
                "message": {"fragments": [{"text": "wo"}, {"text": "rld"}]},
            },
        ]
    }
    chat_file = tmp_path / "chat.json"
    chat_file.write_text(json.dumps(payload), encoding="utf-8")

    parsed = parse_twitch_chat_json(chat_file)
    assert len(parsed) == 2
    assert parsed[0].username == "alice"
    assert parsed[1].message == "world"


def test_parse_twitch_chat_json_raises_when_empty(tmp_path) -> None:
    chat_file = tmp_path / "chat.json"
    chat_file.write_text(json.dumps({"comments": []}), encoding="utf-8")

    with pytest.raises(TwitchChatParseError):
        parse_twitch_chat_json(chat_file)

