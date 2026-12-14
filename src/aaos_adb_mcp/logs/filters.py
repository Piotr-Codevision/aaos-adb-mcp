"""Host-side filters and collapse (milestone M3). Typed stubs."""

from __future__ import annotations

from collections.abc import Sequence

from ..models import LogRecord


def filter_records(
    records: Sequence[LogRecord],
    min_priority: str,
    tags: Sequence[str] | None = None,
    grep: str | None = None,
    since_s: int | None = None,
) -> list[LogRecord]:
    raise NotImplementedError("filters are milestone M3")


def collapse_repeats(records: Sequence[LogRecord]) -> list[tuple[LogRecord, int]]:
    """Collapse consecutive identical (level, tag, message) records into (record, count)."""
    raise NotImplementedError("collapse is milestone M3")
