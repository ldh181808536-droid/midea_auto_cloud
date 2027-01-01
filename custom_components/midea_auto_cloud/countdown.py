"""本地倒计时：云端只低频给一个剩余秒数，显示层自己按时间递减。

美的美居 App 的倒计时是本地跑的：进页面拿一次剩余时间，然后每秒自减，
后台再周期性校准。集成如果只显示云端快照，就会出现"轮询一次跳一大段、
两次轮询之间不动"的问题；如果为了倒计时把轮询调到秒级，又会触发风控。

所以这里把"云端样本"和"显示值"分开：
- 每来一个真实样本（值变化、或从停止切到运行）就重新锚定；
- 样本不变时不重新锚定，避免同一份缓存快照把倒计时冻住；
- 运行中按本地经过时间递减，归零即止；
- 设备给出停止态时直接回到样本值，不再递减。
"""

from __future__ import annotations

import time
from typing import Any


class LocalCountdown:
    """Anchored countdown driven by sparse cloud samples."""

    def __init__(self) -> None:
        self._raw: Any = None
        self._base: float | None = None
        self._anchored_at: float = 0.0
        self._running: bool = False

    def _anchor(self, raw: Any) -> None:
        try:
            self._base = float(raw)
        except (TypeError, ValueError):
            self._base = None
        self._raw = raw
        self._anchored_at = time.monotonic()

    def observe(self, raw: Any, running: bool) -> None:
        """Feed one real sample; re-anchor only when the sample is new."""
        was_running = self._running
        self._running = bool(running)
        if raw != self._raw or (self._running and not was_running):
            self._anchor(raw)

    def remaining(self) -> float | None:
        """Current remaining seconds (locally decremented while running)."""
        if self._base is None:
            return None
        if not self._running:
            return self._base
        return max(0.0, self._base - (time.monotonic() - self._anchored_at))

    @property
    def active(self) -> bool:
        """True while the value must be refreshed every second."""
        if not self._running or self._base is None:
            return False
        remaining = self.remaining()
        return remaining is not None and remaining > 0

    def reset(self) -> None:
        self._raw = None
        self._base = None
        self._anchored_at = 0.0
        self._running = False
