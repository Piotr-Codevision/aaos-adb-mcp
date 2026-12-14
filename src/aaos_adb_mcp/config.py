"""Configuration: environment variables, limits and defaults.

This module is the single source of truth for every limit in the server.
All settings are optional and come from environment variables set by the human
who starts the server. No tool parameter can change them.
"""

from __future__ import annotations

import logging
import os
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from .errors import AdbNotFound, ConfigError

log = logging.getLogger(__name__)

# --- Environment variable names -------------------------------------------------
ENV_ADB_PATH = "ADB_PATH"
ENV_SERIAL = "AAOS_ADB_MCP_SERIAL"
ENV_TIMEOUT_S = "AAOS_ADB_MCP_TIMEOUT_S"
ENV_MAX_CHARS = "AAOS_ADB_MCP_MAX_CHARS"
ENV_MAX_BYTES = "AAOS_ADB_MCP_MAX_BYTES"
ENV_ALLOW_UNREDACTED = "AAOS_ADB_MCP_ALLOW_UNREDACTED"
ENV_ENABLE_DIGEST = "AAOS_ADB_MCP_ENABLE_DIGEST"

# --- adb call limits ------------------------------------------------------------
DEFAULT_TIMEOUT_S = 15.0
MAX_TIMEOUT_S = 60.0
DEFAULT_MAX_BYTES = 2_000_000
HARD_MAX_BYTES = 20_000_000
# stderr of an adb call is only used for error messages.
STDERR_MAX_BYTES = 64_000

# --- Returned text limits -------------------------------------------------------
DEFAULT_MAX_CHARS = 30_000
HARD_MAX_CHARS = 100_000

# --- Tool parameter limits (used by validation and by the M3/M4 tools) -----------
SERIAL_MAX_LEN = 64
TAG_MAX_LEN = 64
LOGCAT_DEFAULT_LINES = 200
LOGCAT_MAX_LINES = 2000
LOGCAT_MAX_TAGS = 10
LOGCAT_DEFAULT_MIN_PRIORITY = "W"
SINCE_MAX_DIGITS = 4
PROPS_DEFAULT_MAX_ITEMS = 100
PROPS_MAX_ITEMS = 300
DUMPSYS_DEFAULT_MAX_CHARS = 20_000

_TRUE = frozenset({"1", "true", "yes", "on"})
_FALSE = frozenset({"", "0", "false", "no", "off"})


@dataclass(frozen=True)
class Config:
    """Effective server configuration. Build it with `load_config()`."""

    adb_path: str | None = None
    """Explicit adb binary from ADB_PATH; None means autodetect."""
    default_serial: str | None = None
    """Serial from AAOS_ADB_MCP_SERIAL; validated when first used."""
    timeout_s: float = DEFAULT_TIMEOUT_S
    max_chars: int = DEFAULT_MAX_CHARS
    max_bytes: int = DEFAULT_MAX_BYTES
    allow_unredacted: bool = False
    """Human-only opt-out of redaction. Never exposed as a tool parameter."""
    enable_digest: bool = False


def load_config(env: Mapping[str, str] | None = None) -> Config:
    """Read configuration from `env` (default: os.environ).

    Raises ConfigError for values that cannot be parsed or are below the minimum.
    Values above a hard maximum are clamped to it, with a warning on stderr.
    """
    env = os.environ if env is None else env
    return Config(
        adb_path=_str(env, ENV_ADB_PATH),
        default_serial=_str(env, ENV_SERIAL),
        timeout_s=_number(env, ENV_TIMEOUT_S, DEFAULT_TIMEOUT_S, 1.0, MAX_TIMEOUT_S, float),
        max_chars=int(_number(env, ENV_MAX_CHARS, DEFAULT_MAX_CHARS, 1000, HARD_MAX_CHARS, int)),
        max_bytes=int(_number(env, ENV_MAX_BYTES, DEFAULT_MAX_BYTES, 10_000, HARD_MAX_BYTES, int)),
        allow_unredacted=_flag(env, ENV_ALLOW_UNREDACTED),
        enable_digest=_flag(env, ENV_ENABLE_DIGEST),
    )


def find_adb(config: Config, env: Mapping[str, str] | None = None) -> str:
    """Locate the adb binary: ADB_PATH, then ANDROID_HOME, ANDROID_SDK_ROOT, then PATH.

    Raises AdbNotFound if none of them gives an executable file.
    """
    env = os.environ if env is None else env
    if config.adb_path:
        if _is_executable(Path(config.adb_path)):
            return config.adb_path
        raise AdbNotFound(f"adb not found: {ENV_ADB_PATH} does not point to an executable file")
    for var in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        root = env.get(var)
        if root:
            candidate = Path(root) / "platform-tools" / "adb"
            if _is_executable(candidate):
                return str(candidate)
    found = shutil.which("adb", path=env.get("PATH"))
    if found:
        return found
    raise AdbNotFound(
        "adb not found: install Android platform-tools, or set ADB_PATH or ANDROID_HOME"
    )


def _is_executable(path: Path) -> bool:
    return path.is_file() and os.access(path, os.X_OK)


def _str(env: Mapping[str, str], name: str) -> str | None:
    value = env.get(name, "").strip()
    return value or None


def _flag(env: Mapping[str, str], name: str) -> bool:
    raw = env.get(name, "").strip().lower()
    if raw in _TRUE:
        return True
    if raw in _FALSE:
        return False
    raise ConfigError(f"{name} must be 0 or 1")


def _number(
    env: Mapping[str, str],
    name: str,
    default: float,
    minimum: float,
    maximum: float,
    kind: type[int] | type[float],
) -> float:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = kind(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a number, got {raw!r}") from None
    if value != value or value < minimum:  # NaN or too small
        raise ConfigError(f"{name} must be at least {minimum:g}")
    if value > maximum:
        log.warning("%s=%s is above the maximum; using %g", name, raw, maximum)
        return maximum
    return value
