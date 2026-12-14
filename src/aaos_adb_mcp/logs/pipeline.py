"""LogPipeline seam (milestone M3).

A small protocol so an optional logcat-digest implementation could be plugged in
later (Level 1 in PROJECT_BRIEF.md section 6). The built-in implementation is the
default. Do not import logcat_digest here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..config import DEFAULT_MAX_CHARS, LOGCAT_DEFAULT_MIN_PRIORITY
from ..models import LogcatMeta


@dataclass(frozen=True)
class PipelineOptions:
    min_priority: str = LOGCAT_DEFAULT_MIN_PRIORITY
    tags: tuple[str, ...] = ()
    grep: str | None = None
    since: str | None = None
    collapse_repeats: bool = True
    max_chars: int = DEFAULT_MAX_CHARS
    redact: bool = True


@dataclass(frozen=True)
class ProcessedLog:
    meta: LogcatMeta
    text: str


class LogPipeline(Protocol):
    def process(self, raw_text: str, options: PipelineOptions) -> ProcessedLog: ...


class BuiltinLogPipeline:
    def process(self, raw_text: str, options: PipelineOptions) -> ProcessedLog:
        raise NotImplementedError("the built-in pipeline is milestone M3")
