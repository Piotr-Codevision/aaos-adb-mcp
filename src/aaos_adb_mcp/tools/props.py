"""Tool: get_props (milestone M4). Typed stub: NOT registered with the server.

Spec (PROJECT_BRIEF.md 5.4): runs `shell getprop` with no user input on the
device command line; parses `[key]: [value]`; filters by prefix/names on the
host; redacts values of keys in redact.SENSITIVE_PROP_KEYS.
"""

from __future__ import annotations

from ..adb import AdbRunner
from ..config import Config


def get_props(
    runner: AdbRunner,
    config: Config,
    serial: str | None = None,
    prefix: str | None = None,
    names: list[str] | None = None,
    max_items: int = 100,
) -> dict[str, str]:
    raise NotImplementedError("get_props is milestone M4")
