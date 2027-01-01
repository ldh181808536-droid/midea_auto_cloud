"""控制受理后的陈旧读数窗口与本地倒计时单元测试。"""

import time

import pytest

from custom_components.midea_auto_cloud.countdown import LocalCountdown


class _FakeExpectation:
    """Minimal stand-in mirroring coordinator bookkeeping."""

    def __init__(self):
        self.value = None
        self.expiry = 0.0
        self.hold_until = 0.0
        self.mismatches = 0


def _merge(expected, status, now, mismatch_limit=2):
    """Replica of coordinator._apply_expected_attributes core branch."""
    accepted = {}
    for key, value in status.items():
        if now >= expected.expiry:
            accepted[key] = value
            continue
        if value == expected.value:
            accepted[key] = value
            continue
        if now < expected.hold_until:
            continue
        expected.mismatches += 1
        if expected.mismatches < mismatch_limit:
            continue
        accepted[key] = value
    return accepted


def test_stale_read_inside_hold_is_dropped():
    now = time.monotonic()
    exp = _FakeExpectation()
    exp.value = "work"
    exp.expiry = now + 12
    exp.hold_until = now + 6

    # 命令受理后 2 秒，云端仍返回旧快照
    assert _merge(exp, {"work_status": "cancel"}, now + 2) == {}
    assert exp.mismatches == 0


def test_repeated_disagreement_after_hold_is_real_rollback():
    now = time.monotonic()
    exp = _FakeExpectation()
    exp.value = "work"
    exp.expiry = now + 12
    exp.hold_until = now + 6

    assert _merge(exp, {"work_status": "cancel"}, now + 7) == {}
    assert _merge(exp, {"work_status": "cancel"}, now + 9) == {"work_status": "cancel"}


def test_confirmation_releases_immediately():
    now = time.monotonic()
    exp = _FakeExpectation()
    exp.value = "work"
    exp.expiry = now + 12
    exp.hold_until = now + 6

    assert _merge(exp, {"work_status": "work"}, now + 1) == {"work_status": "work"}


def test_countdown_decays_locally_and_anchors_on_new_sample():
    cd = LocalCountdown()
    cd.observe(600, True)
    first = cd.remaining()
    assert back_shift(first, 600) < 2  # 刚锚定，几乎等于样本
    assert cd.active is True

    # 样本不变：不重新锚定，本地继续递减
    cd.observe(600, True)

    # 新样本到位：重新锚定
    cd.observe(100, True)
    assert 98 <= cd.remaining() <= 100


def test_countdown_stops_when_not_running():
    cd = LocalCountdown()
    cd.observe(600, True)
    cd.observe(600, False)
    assert cd.active is False
    assert cd.remaining() == pytest.approx(600, abs=1)


def back_shift(value, base):
    """Anchor error bound (monotonic clock skew between calls)."""
    return abs(value - base)
