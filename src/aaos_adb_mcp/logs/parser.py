"""threadtime parsing (milestone M3). Typed stub.

Lines that do not match the threadtime header (e.g. stack-trace continuation
lines) attach to the previous record. `line_no` is the 1-based line number in
the fetched data.
"""

from __future__ import annotations

from ..models import LogRecord


def parse_threadtime(text: str) -> list[LogRecord]:
    raise NotImplementedError("parser is milestone M3")
