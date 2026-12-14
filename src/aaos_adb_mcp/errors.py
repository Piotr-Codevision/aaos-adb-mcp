"""Error hierarchy.

Messages are short and written for the model to act on: they say what is wrong
and what to do next, without stack traces. This module does not depend on the
MCP SDK; the server converts AdbError into the SDK's ToolError at the tool
boundary (see server.py).
"""

from __future__ import annotations


class ConfigError(ValueError):
    """An environment variable has an invalid value. Raised at startup."""


class AdbError(Exception):
    """Base class for every failure a tool reports to the model."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message

    def __str__(self) -> str:
        return self.message


class AdbNotFound(AdbError):
    """The adb binary could not be located or started."""


class NoDevice(AdbError):
    """No device is connected, or the requested serial is not connected."""


class MultipleDevices(AdbError):
    """Several devices are ready and no serial was given."""

    def __init__(self, serials: list[str]) -> None:
        super().__init__(f"multiple devices: pass serial ({', '.join(serials)})")
        self.serials = serials


class Unauthorized(AdbError):
    """The device has not accepted this host's adb key."""


class DeviceNotReady(AdbError):
    """The device is connected but not usable (offline, recovery, no permissions, ...)."""


class AdbTimeout(AdbError):
    """An adb call did not finish in time."""

    def __init__(self, timeout_s: float) -> None:
        super().__init__(f"timed out after {timeout_s:g} s")
        self.timeout_s = timeout_s


class AdbCommandFailed(AdbError):
    """adb exited with a nonzero status for another reason."""


class InvalidArgument(AdbError):
    """A tool argument failed validation. The message names the field."""

    def __init__(self, field: str, reason: str) -> None:
        super().__init__(f"invalid {field}: {reason}")
        self.field = field
