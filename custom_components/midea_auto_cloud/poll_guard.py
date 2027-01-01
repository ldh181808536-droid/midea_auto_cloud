"""Shared cloud-polling guard: pause on rejection and alert via push_hub."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

_BLOCK_MARKERS = (
    "blacklist",
    "black list",
    "黑名单",
    "forbidden",
    "access denied",
    "permission denied",
    "denied access",
    "unauthorized",
    "未授权",
    "拒绝访问",
    "访问被拒",
    "封禁",
    "banned",
    "risk control",
    "风控",
    "risk-control",
    "账号异常",
    "异常访问",
    "限制访问",
    "http 401",
    "http 403",
    "status 401",
    "status 403",
    "rate_limited",
    "rate limit",
    "too many requests",
)


def is_poll_blocked(value: Any) -> bool:
    """Return True when an error text looks like a blacklist/rejection response."""
    text = str(value or "").lower()
    if not text:
        return False
    return any(marker in text for marker in _BLOCK_MARKERS)


class PollGuard:
    """Track paused polling state and send one deduplicated push per pause."""

    def __init__(self, hass: HomeAssistant, name: str, title: str) -> None:
        self.hass = hass
        self.name = name
        self.title = title
        self.paused = False
        self.reason = ""
        self._alerted = False

    def reset(self) -> None:
        """Clear paused state (used after recovery or a manual refresh)."""
        self.paused = False
        self.reason = ""
        self._alerted = False

    async def async_pause(self, reason: Any) -> None:
        """Mark polling paused and alert once until reset."""
        text = str(reason or "云端拒绝访问")
        transition = not self.paused
        self.paused = True
        self.reason = text
        if transition or not self._alerted:
            self._alerted = True
            await self._async_alert(text)

    async def _async_alert(self, reason: str) -> None:
        title = f"{self.title} 已暂停自动轮询"
        message = (
            f"{self.title} 收到黑名单/拒绝响应，已暂停自动拉取。"
            f"原因：{reason}。请在确认账号状态后点击“立即刷新”手动重试。"
        )
        try:
            if self.hass.services.has_service("push_hub", "send"):
                await self.hass.services.async_call(
                    "push_hub",
                    "send",
                    {"title": title, "message": message},
                    blocking=False,
                )
            else:
                persistent_notification.async_create(
                    self.hass,
                    message,
                    title=title,
                    notification_id=f"poll_paused_{self.name}",
                )
        except Exception:  # noqa: BLE001
            _LOGGER.exception("发送轮询暂停告警失败")
