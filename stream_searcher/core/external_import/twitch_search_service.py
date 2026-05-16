from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from stream_searcher.core.external_import.models import ExternalMediaItem


class TwitchApiError(RuntimeError):
    """Raised when Twitch API search/auth fails."""


@dataclass(slots=True)
class TwitchUser:
    id: str
    login: str
    display_name: str


class TwitchSearchService:
    def __init__(self, client_id: str, client_secret: str) -> None:
        self.client_id = client_id.strip()
        self.client_secret = client_secret.strip()
        self._app_token: str | None = None
        self._token_expires_at: datetime | None = None

    def list_vods(self, username: str, limit: int = 20) -> list[ExternalMediaItem]:
        user = self.get_user(username)
        payload = self._helix_get(
            "videos",
            {"user_id": user.id, "first": str(max(1, min(limit, 100))), "type": "archive"},
        )
        items = []
        for row in payload.get("data", []):
            items.append(
                ExternalMediaItem(
                    platform="twitch",
                    item_type="twitch_vod",
                    external_id=str(row.get("id") or ""),
                    title=row.get("title") or f"VOD {row.get('id')}",
                    url=row.get("url") or f"https://www.twitch.tv/videos/{row.get('id')}",
                    author=row.get("user_name") or user.display_name,
                    channel_id=row.get("user_id") or user.id,
                    duration=_parse_twitch_duration(row.get("duration")),
                    published_at=row.get("created_at"),
                    thumbnail_url=row.get("thumbnail_url"),
                    view_count=_safe_int(row.get("view_count")),
                    raw_json=json.dumps(row, ensure_ascii=False),
                )
            )
        return items

    def list_clips(self, username: str, limit: int = 20) -> list[ExternalMediaItem]:
        user = self.get_user(username)
        payload = self._helix_get(
            "clips",
            {"broadcaster_id": user.id, "first": str(max(1, min(limit, 100)))},
        )
        items = []
        for row in payload.get("data", []):
            clip_id = str(row.get("id") or "").strip()
            if not clip_id:
                continue

            # Prefer channel-based clip URL to avoid creator-name URL confusion.
            channel_clip_url = f"https://www.twitch.tv/{user.login}/clip/{clip_id}"
            items.append(
                ExternalMediaItem(
                    platform="twitch",
                    item_type="twitch_clip",
                    external_id=clip_id,
                    title=row.get("title") or f"Clip {row.get('id')}",
                    url=channel_clip_url,
                    author=row.get("broadcaster_name") or user.display_name,
                    channel_id=row.get("broadcaster_id") or user.id,
                    duration=_safe_float(row.get("duration")),
                    published_at=row.get("created_at"),
                    thumbnail_url=row.get("thumbnail_url"),
                    view_count=_safe_int(row.get("view_count")),
                    raw_json=json.dumps(row, ensure_ascii=False),
                )
            )
        return items

    def get_user(self, username: str) -> TwitchUser:
        login = username.strip().lstrip("@").lower()
        if not login:
            raise TwitchApiError("Введите Twitch username")
        payload = self._helix_get("users", {"login": login})
        data = payload.get("data", [])
        if not data:
            raise TwitchApiError(f"Twitch пользователь '{login}' не найден")
        row = data[0]
        return TwitchUser(
            id=str(row.get("id")),
            login=row.get("login") or login,
            display_name=row.get("display_name") or login,
        )

    def _ensure_token(self) -> str:
        now = datetime.now(timezone.utc)
        if self._app_token and self._token_expires_at and now < self._token_expires_at:
            return self._app_token

        if not self.client_id or not self.client_secret:
            raise TwitchApiError("Не заданы Twitch Client ID/Secret в настройках")

        body = urlencode(
            {
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "grant_type": "client_credentials",
            }
        ).encode("utf-8")
        request = Request(
            "https://id.twitch.tv/oauth2/token",
            data=body,
            method="POST",
        )
        try:
            with urlopen(request, timeout=25) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            raise TwitchApiError(f"Ошибка авторизации Twitch API: {exc}") from exc

        token = payload.get("access_token")
        expires_in = int(payload.get("expires_in", 3600))
        if not token:
            raise TwitchApiError("Twitch API не вернул access token")

        self._app_token = token
        self._token_expires_at = now.replace(microsecond=0) + _seconds(expires_in - 60)
        return token

    def _helix_get(self, endpoint: str, params: dict[str, str]) -> dict:
        token = self._ensure_token()
        query = urlencode(params)
        url = f"https://api.twitch.tv/helix/{endpoint}?{query}"
        request = Request(
            url,
            headers={
                "Client-Id": self.client_id,
                "Authorization": f"Bearer {token}",
            },
            method="GET",
        )
        try:
            with urlopen(request, timeout=25) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            raise TwitchApiError(f"Twitch API запрос не удался: {exc}") from exc


def _seconds(seconds: int):
    from datetime import timedelta

    return timedelta(seconds=max(0, seconds))


def _safe_float(value: object) -> float | None:
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _safe_int(value: object) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _parse_twitch_duration(value: object) -> float | None:
    if not isinstance(value, str):
        return _safe_float(value)

    total = 0
    number = ""
    multipliers = {"h": 3600, "m": 60, "s": 1}
    for ch in value.strip().lower():
        if ch.isdigit():
            number += ch
            continue
        if ch in multipliers and number:
            total += int(number) * multipliers[ch]
            number = ""
    if total > 0:
        return float(total)
    return None
