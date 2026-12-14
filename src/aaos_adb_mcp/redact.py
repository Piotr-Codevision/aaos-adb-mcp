"""Redaction of logcat, getprop and dumpsys text (milestone M3; spec only for now).

Best effort. Patterns (PROJECT_BRIEF.md section 7): e-mail addresses, IPv4/IPv6,
MAC addresses, device serial numbers, bearer/API-token-looking strings, long hex
or base64 secrets, `password=` / `token=` / `key=` assignments. Replacements are
typed placeholders: <email>, <ip>, <mac>, <serial>, <secret>.

Redaction is on by default. Only the human can turn it off, with
AAOS_ADB_MCP_ALLOW_UNREDACTED=1 (config.Config.allow_unredacted); no tool
parameter exposes it.
"""

from __future__ import annotations

from .models import LogRecord

# getprop keys whose values are always redacted (M4). VERIFY the AAOS-specific
# names on the emulator before adding any; only generic Android keys are listed.
SENSITIVE_PROP_KEYS: frozenset[str] = frozenset(
    {
        "ro.serialno",
        "ro.boot.serialno",
    }
)


def redact_text(text: str) -> tuple[str, bool]:
    """Return (redacted text, whether anything was replaced). Not implemented until M3."""
    raise NotImplementedError("redaction is milestone M3")


def redact_record(record: LogRecord) -> LogRecord:
    """Return a copy of `record` with message and raw redacted. Not implemented until M3."""
    raise NotImplementedError("redaction is milestone M3")
