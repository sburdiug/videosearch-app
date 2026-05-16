from __future__ import annotations

from stream_searcher.core.external_import.twitch_search_service import TwitchSearchService, TwitchUser


class FakeTwitchSearchService(TwitchSearchService):
    def __init__(self, clips_payload: dict) -> None:
        super().__init__("cid", "secret")
        self._clips_payload = clips_payload

    def get_user(self, username: str) -> TwitchUser:
        return TwitchUser(id="123", login="targetuser", display_name="TargetUser")

    def _helix_get(self, endpoint: str, params: dict[str, str]) -> dict:
        if endpoint == "clips":
            return self._clips_payload
        raise AssertionError(f"unexpected endpoint: {endpoint}")


def test_list_clips_normalizes_url_without_extra_filtering() -> None:
    payload = {
        "data": [
            {
                "id": "clip_ok",
                "broadcaster_id": "123",
                "broadcaster_name": "TargetUser",
                "creator_name": "OtherCreator",
                "url": "https://www.twitch.tv/othercreator/clip/clip_ok",
                "duration": 30.2,
                "created_at": "2026-05-16T12:00:00Z",
                "thumbnail_url": "https://img/ok.jpg",
                "view_count": 100,
            },
        ]
    }
    service = FakeTwitchSearchService(payload)
    items = service.list_clips("targetuser")

    assert len(items) == 1
    assert items[0].external_id == "clip_ok"
    assert items[0].channel_id == "123"
    assert items[0].url == "https://www.twitch.tv/targetuser/clip/clip_ok"
