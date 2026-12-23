"""One pace for every session on this machine that reads web.archive.org.

They all share one IP, and Wayback refuses everybody when they go too fast together. Call
``wait_turn()`` right before each request and ``note_refusal()`` after a refused connection or a
429. The gap shrinks after each request and doubles after a refusal, which also pauses everyone.
Callers add no sleeps of their own.

The lock file's place and content are the ones the old-site crawls already use, so a crawl on
the old copy of this script and one on this module keep a single pace.
"""
import fcntl
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO

LOCK = Path(f"/tmp/claude-{os.getuid()}/wayback_gate.lock")
MIN_GAP = 1.5
MAX_GAP = 20.0
SHRINK = 0.97
PAUSE = 120.0


@contextmanager
def _locked() -> Iterator[IO[str]]:
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with LOCK.open("a+") as file:
        fcntl.flock(file, fcntl.LOCK_EX)  # released when the file closes
        yield file


def _read(file: IO[str]) -> tuple[float, float, float]:
    """(time of the last request, paused until, gap)."""
    file.seek(0)
    parts = [float(p) for p in file.read().split()]
    return tuple((parts + [0.0, 0.0, MIN_GAP][len(parts):])[:3])


def _write(file: IO[str], last: float, paused_until: float, gap: float) -> None:
    file.seek(0)
    file.truncate()
    file.write(f"{last} {paused_until} {gap}")
    file.flush()


def wait_turn() -> None:
    with _locked() as file:
        last, paused_until, gap = _read(file)
        now = time.time()
        time.sleep(max(last + gap - now, paused_until - now, 0))
        _write(file, time.time(), paused_until, max(MIN_GAP, gap * SHRINK))


def note_refusal() -> None:
    with _locked() as file:
        last, paused_until, gap = _read(file)
        now = time.time()
        if paused_until <= now:  # otherwise another session reported the same refusal
            _write(file, last, now + PAUSE, min(MAX_GAP, gap * 2))
