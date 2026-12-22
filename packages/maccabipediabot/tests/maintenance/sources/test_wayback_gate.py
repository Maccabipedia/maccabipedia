"""The gate's file is shared with the crawls' older copy of it: "last paused_until gap"."""
import pytest

from maccabipediabot.maintenance.sources import wayback_gate as tool


@pytest.fixture
def clock(tmp_path, monkeypatch):
    monkeypatch.setattr(tool, "LOCK", tmp_path / "gate" / "wayback_gate.lock")
    now = [1000.0]
    monkeypatch.setattr(tool.time, "time", lambda: now[0])
    monkeypatch.setattr(tool.time, "sleep", lambda seconds: now.__setitem__(0, now[0] + seconds))
    return now


def test_requests_keep_the_gap(clock):
    tool.wait_turn()
    tool.wait_turn()
    assert clock[0] == 1000 + tool.MIN_GAP


def test_a_refusal_pauses_everyone_and_slows_down_once(clock):
    tool.wait_turn()
    tool.note_refusal()
    tool.note_refusal()  # another session, the same refusal
    assert tool.LOCK.read_text() == f"1000.0 {1000 + tool.PAUSE} {2 * tool.MIN_GAP}"
    tool.wait_turn()
    assert clock[0] == 1000 + tool.PAUSE
