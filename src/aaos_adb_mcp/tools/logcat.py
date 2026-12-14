"""Tool: logcat (milestone M3). Typed stub: NOT registered with the server.

Spec (PROJECT_BRIEF.md 5.3): device command built only from validated parts,
`logcat -d -v threadtime -t <lines> [-b <buffers>] [filterspecs]`; parse, filter
(level, tags, grep on the host, since relative to the newest fetched record),
collapse repeats, keep crash blocks whole, redact, enforce the character cap.

VERIFY on the AAOS emulator: whether `-t N` applies before or after filterspecs
(if before, over-fetch and trim on the host), and which buffers exist.
"""

from __future__ import annotations

from ..adb import AdbRunner
from ..config import Config
from ..models import LogcatResult


def logcat(
    runner: AdbRunner,
    config: Config,
    serial: str | None = None,
    lines: int = 200,
    min_priority: str = "W",
    tags: list[str] | None = None,
    buffers: list[str] | None = None,
    grep: str | None = None,
    since: str | None = None,
    collapse_repeats: bool = True,
) -> LogcatResult:
    raise NotImplementedError("logcat is milestone M3")
