"""Allowlists: the only dumpsys services and logcat buffers the server will request.

Extending these is a code change reviewed by the owner, never a runtime option.
Ask the owner before adding entries (see CLAUDE.md).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class DumpsysService:
    name: str
    note: str
    """One line for the model: what the service shows and when it helps."""
    max_chars: int
    """Per-service cap on returned characters (the global hard cap still applies)."""


# Initial allowlist: a proposal to review (PROJECT_BRIEF.md 5.5).
# Notes describe generic Android behaviour. VERIFY each entry's output, size and
# usefulness on the AAOS emulator during M4 and adjust notes and caps.
#
# Deliberately excluded because they tend to contain personal data:
# account, wifi, location, telephony.registry, notification, clipboard
# (and anything not listed here).
_SERVICES: tuple[DumpsysService, ...] = (
    # VERIFY: service name and output on the AAOS emulator.
    DumpsysService(
        "car_service",
        "Car service state on AAOS builds (car subsystems and their status).",
        20_000,
    ),
    DumpsysService(
        "activity",
        "Activity manager: processes, tasks, recent ANRs and crashes. Large; keep max_chars small.",
        20_000,
    ),
    DumpsysService("power", "Power manager: wakefulness, wake locks, display power state.", 15_000),
    DumpsysService("battery", "Battery level, charging state and health.", 5_000),
    DumpsysService("display", "Displays, their modes and states.", 15_000),
    DumpsysService("meminfo", "Memory usage per process and totals.", 20_000),
    DumpsysService("user", "Android users and their states (AAOS uses multiple users).", 10_000),
    DumpsysService("window", "Window manager: displays, focused window, window stack.", 20_000),
)

DUMPSYS_ALLOWLIST: Mapping[str, DumpsysService] = MappingProxyType({s.name: s for s in _SERVICES})

# VERIFY which buffers the AAOS emulator exposes (`adb logcat -g -b all`).
# `radio` is excluded on purpose: it can carry telephony identifiers.
LOGCAT_BUFFERS: frozenset[str] = frozenset({"main", "system", "crash", "events"})
LOGCAT_DEFAULT_BUFFERS: tuple[str, ...] = ("main", "system", "crash")

LOGCAT_PRIORITIES: tuple[str, ...] = ("V", "D", "I", "W", "E", "F")
