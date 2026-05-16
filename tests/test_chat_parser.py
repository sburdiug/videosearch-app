from __future__ import annotations

import json

import pytest

from stream_searcher.core.chat_parser import ChatParseError, parse_chat_file, parse_time_offset


def test_parse_time_offset() -> None:
    assert parse_time_offset(12) == 12.0
    assert parse_time_offset("75") == 75.0
    assert parse_time_offset("01:15") == 75.0
    assert parse_time_offset("01:02:03") == 3723.0
    assert parse_time_offset("wrong") is None


def test_parse_chat_json_ok(tmp_path) -> None:
    payload = [
        {"time_offset": 10, "username": "alice", "message": "hello"},
        {"timestamp": "00:00:15", "user": "bob", "text": "world"},
    ]
    chat_file = tmp_path / "chat.json"
    chat_file.write_text(json.dumps(payload), encoding="utf-8")

    parsed = parse_chat_file(chat_file)
    assert len(parsed) == 2
    assert parsed[0].time_offset == 10
    assert parsed[1].username == "bob"


def test_parse_chat_json_requires_timestamps(tmp_path) -> None:
    payload = [{"username": "alice", "message": "hello"}]
    chat_file = tmp_path / "chat.json"
    chat_file.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ChatParseError):
        parse_chat_file(chat_file)


def test_parse_chat_txt_ok(tmp_path) -> None:
    txt = "[00:00:10] alice: hello\n00:00:12 - bob: world"
    chat_file = tmp_path / "chat.txt"
    chat_file.write_text(txt, encoding="utf-8")

    parsed = parse_chat_file(chat_file)
    assert len(parsed) == 2
    assert parsed[0].username == "alice"
    assert parsed[1].message == "world"

