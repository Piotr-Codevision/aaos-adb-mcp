"""Data models returned by tools or passed between modules.

Plain dataclasses: the MCP SDK derives tool output schemas from them.
The log record model matches the planned logcat-digest design
({line_no, time, pid, tid, level, tag, message}) so the projects stay convertible.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Device:
    """One line of `adb devices -l`."""

    serial: str
    state: str
    """adb state: device, offline, unauthorized, recovery, no permissions, ..."""
    model: str | None = None
    product: str | None = None
    device: str | None = None
    transport_id: str | None = None


@dataclass(frozen=True)
class DeviceList:
    """Result of list_devices. An object, so even an empty list yields one JSON text block."""

    devices: list[Device]


@dataclass(frozen=True)
class AllowedService:
    """One entry of the dumpsys allowlist, as shown to the model."""

    name: str
    note: str
    max_chars: int


@dataclass(frozen=True)
class AllowedServiceList:
    """Result of list_allowed_dumpsys_services."""

    services: list[AllowedService]


# --- M3 (logcat): models only, no behaviour yet -----------------------------------


@dataclass(frozen=True)
class LogRecord:
    line_no: int
    """1-based line number in the fetched data."""
    time: str
    """threadtime timestamp as printed (`MM-DD HH:MM:SS.mmm`, no year)."""
    pid: int
    tid: int
    level: str
    tag: str
    message: str
    raw: str
    """The original line(s), including attached continuation lines."""


@dataclass(frozen=True)
class LogcatMeta:
    requested_lines: int
    fetched_lines: int
    returned_lines: int
    collapsed_groups: int
    truncated: bool
    redacted: bool
    min_priority: str
    since: str | None


@dataclass(frozen=True)
class LogcatResult:
    device: str
    meta: LogcatMeta
    text: str
