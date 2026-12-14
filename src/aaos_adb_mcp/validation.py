"""Validators for every value that may reach a device command line.

`adb shell ...` and `adb logcat ...` hand their arguments to the device shell,
which interprets them. So every such value must pass a strict allowlist or
regex here first. Rules:

- Only `str` is accepted where a string is expected (no bytes, no None).
- Regexes are ASCII-only and use `fullmatch`, so a trailing newline never
  slips through the way it would with `re.match(r"^...$")`.
- Error messages name the field but do not echo the rejected value.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

from . import config
from .allowlist import DUMPSYS_ALLOWLIST, LOGCAT_BUFFERS, LOGCAT_PRIORITIES
from .errors import InvalidArgument

SERIAL_RE = re.compile(rf"[A-Za-z0-9._:\-]{{1,{config.SERIAL_MAX_LEN}}}", re.ASCII)
TAG_RE = re.compile(rf"[A-Za-z0-9_.\-]{{1,{config.TAG_MAX_LEN}}}", re.ASCII)
SINCE_RE = re.compile(rf"([0-9]{{1,{config.SINCE_MAX_DIGITS}}})([smh])", re.ASCII)

_SINCE_UNIT_S = {"s": 1, "m": 60, "h": 3600}


def validate_serial(value: object, field: str = "serial") -> str:
    """Return `value` if it is a plausible adb serial (`emulator-5554`, `host:port`, ...)."""
    s = _require_str(value, field)
    if not SERIAL_RE.fullmatch(s):
        raise InvalidArgument(
            field, f"must be 1-{config.SERIAL_MAX_LEN} characters of A-Z a-z 0-9 . _ : -"
        )
    return s


def validate_tag(value: object, field: str = "tag") -> str:
    s = _require_str(value, field)
    if not TAG_RE.fullmatch(s):
        raise InvalidArgument(
            field, f"must be 1-{config.TAG_MAX_LEN} characters of A-Z a-z 0-9 _ . -"
        )
    return s


def validate_tags(values: object, field: str = "tags") -> list[str]:
    items = _require_list(values, field)
    if len(items) > config.LOGCAT_MAX_TAGS:
        raise InvalidArgument(field, f"at most {config.LOGCAT_MAX_TAGS} tags")
    return [validate_tag(v, field) for v in items]


def validate_service(value: object, field: str = "service") -> str:
    """Exact membership in DUMPSYS_ALLOWLIST. No normalisation (case, spaces)."""
    s = _require_str(value, field)
    if s not in DUMPSYS_ALLOWLIST:
        raise InvalidArgument(
            field, "not in the allowlist; call list_allowed_dumpsys_services for the allowed names"
        )
    return s


def validate_priority(value: object, field: str = "min_priority") -> str:
    s = _require_str(value, field)
    if s not in LOGCAT_PRIORITIES:
        raise InvalidArgument(field, f"must be one of {' '.join(LOGCAT_PRIORITIES)}")
    return s


def validate_buffer(value: object, field: str = "buffer") -> str:
    s = _require_str(value, field)
    if s not in LOGCAT_BUFFERS:
        raise InvalidArgument(field, f"must be one of {', '.join(sorted(LOGCAT_BUFFERS))}")
    return s


def validate_buffers(values: object, field: str = "buffers") -> list[str]:
    items = _require_list(values, field)
    if not items:
        raise InvalidArgument(field, "must not be empty")
    out: list[str] = []
    for v in items:
        b = validate_buffer(v, field)
        if b not in out:
            out.append(b)
    return out


def validate_since(value: object, field: str = "since") -> str:
    """A duration like `90s`, `5m`, `1h` (1-4 digits and one unit)."""
    s = _require_str(value, field)
    if not SINCE_RE.fullmatch(s):
        raise InvalidArgument(field, "must look like 90s, 5m or 1h (1-4 digits, then s, m or h)")
    return s


def since_to_seconds(value: str) -> int:
    """Convert an already validated `since` value to seconds."""
    m = SINCE_RE.fullmatch(validate_since(value))
    if m is None:  # unreachable: validate_since already matched
        raise InvalidArgument("since", "unparseable duration")
    return int(m.group(1)) * _SINCE_UNIT_S[m.group(2)]


def validate_int_range(value: object, field: str, minimum: int, maximum: int) -> int:
    """An int in [minimum, maximum]. Rejects bool (a subclass of int) and floats."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidArgument(field, "must be an integer")
    if not minimum <= value <= maximum:
        raise InvalidArgument(field, f"must be between {minimum} and {maximum}")
    return value


def _require_str(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise InvalidArgument(field, "must be a string")
    return value


def _require_list(values: object, field: str) -> Sequence[object]:
    # A bare string is iterable; refuse it so "main" is not read as ["m","a","i","n"].
    if isinstance(values, str | bytes) or not isinstance(values, Iterable):
        raise InvalidArgument(field, "must be a list")
    return list(values)
