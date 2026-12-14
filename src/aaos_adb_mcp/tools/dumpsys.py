"""Tool: dumpsys (milestone M4). Typed stub: NOT registered with the server.

Spec (PROJECT_BRIEF.md 5.5): `shell dumpsys <service>` only after an exact-match
check against allowlist.DUMPSYS_ALLOWLIST; no caller arguments in v1; output is
redacted and capped (head plus a short tail, with a marker).

VERIFY on the AAOS emulator: the `car_service` name and its output.
"""

from __future__ import annotations

from ..adb import AdbRunner
from ..config import Config


def dumpsys(
    runner: AdbRunner,
    config: Config,
    service: str,
    serial: str | None = None,
    max_chars: int = 20_000,
) -> str:
    raise NotImplementedError("dumpsys is milestone M4")
