from __future__ import annotations

from stream_searcher.core.external_import.youtube_service import YouTubeService


class FakeYtDlpRunner:
    def __init__(self, payload):
        self.payload = payload

    def get_info(self, url, flat_playlist=False, playlist_end=None):  # noqa: ANN001, ANN201
        return self.payload


def test_resolve_video_maps_fields() -> None:
    payload = {
        "id": "abc123",
        "title": "Test Video",
        "webpage_url": "https://www.youtube.com/watch?v=abc123",
        "channel": "MyChannel",
        "channel_id": "channel_1",
        "duration": 95,
        "upload_date": "20260501",
        "thumbnail": "https://img.example/thumb.jpg",
        "view_count": 1200,
    }
    service = YouTubeService(FakeYtDlpRunner(payload))
    item = service.resolve_video("https://www.youtube.com/watch?v=abc123")

    assert item.external_id == "abc123"
    assert item.item_type == "youtube_video"
    assert item.author == "MyChannel"
    assert item.duration == 95
    assert item.published_at == "2026-05-01"


def test_search_by_channel_uses_entries() -> None:
    payload = {
        "entries": [
            {
                "id": "id1",
                "title": "First",
                "url": "https://www.youtube.com/watch?v=id1",
                "channel": "A",
            },
            {
                "id": "id2",
                "title": "Second",
                "url": "https://www.youtube.com/shorts/id2",
                "channel": "A",
            },
        ]
    }
    service = YouTubeService(FakeYtDlpRunner(payload))
    items = service.search_by_channel("@name", limit=10)

    assert len(items) == 2
    assert items[0].external_id == "id1"
    assert items[1].item_type == "youtube_short"

