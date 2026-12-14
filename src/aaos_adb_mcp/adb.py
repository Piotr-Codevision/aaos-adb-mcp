"""adb access: the AdbRunner seam, the subprocess implementation, and device resolution.

Hard rules enforced here:
- subprocess with an argument list, never `shell=True`;
- a timeout on every call and a byte cap on stdout while reading;
- the serial is validated again right before it is placed on the command line.

Callers are responsible for validating any other value they put into `args`
(see validation.py). Values that reach `adb shell`/`adb logcat` are interpreted
by the device shell.
"""

from __future__ import annotations

import io
import logging
import re
import subprocess
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from .config import STDERR_MAX_BYTES, Config, find_adb
from .errors import (
    AdbCommandFailed,
    AdbError,
    AdbNotFound,
    AdbTimeout,
    DeviceNotReady,
    InvalidArgument,
    MultipleDevices,
    NoDevice,
    Unauthorized,
)
from .models import Device
from .validation import validate_serial

log = logging.getLogger(__name__)

_READ_CHUNK = 64 * 1024
_JOIN_GRACE_S = 2.0


@dataclass(frozen=True)
class AdbResult:
    args: tuple[str, ...]
    """Arguments after the adb binary (including `-s <serial>` when given)."""
    returncode: int
    stdout: str
    stderr: str
    truncated: bool = False
    """True if stdout hit the byte cap and adb was stopped early."""


class AdbRunner(Protocol):
    """Runs one adb command. Implementations: SubprocessAdbRunner, tests' FakeAdbRunner."""

    def run(self, args: Sequence[str], *, serial: str | None = None) -> AdbResult:
        """Run `adb [-s serial] <args>`.

        Returns the result for any exit status. Raises AdbNotFound, AdbTimeout
        or InvalidArgument; never returns a partial result after a timeout.
        """
        ...


class SubprocessAdbRunner:
    """Runs the real adb binary with a timeout and a stdout byte cap."""

    def __init__(self, config: Config, adb_path: str | None = None) -> None:
        self._config = config
        self._adb_path = adb_path

    def _adb(self) -> str:
        # Resolved lazily so the server starts (and can report "adb not found") without adb.
        if self._adb_path is None:
            self._adb_path = find_adb(self._config)
        return self._adb_path

    def run(self, args: Sequence[str], *, serial: str | None = None) -> AdbResult:
        full_args: list[str] = []
        if serial is not None:
            full_args += ["-s", validate_serial(serial)]
        for a in args:
            if not isinstance(a, str) or "\x00" in a:
                raise InvalidArgument("adb argument", "must be a string without NUL characters")
            full_args.append(a)

        cmd = [self._adb(), *full_args]
        timeout_s = self._config.timeout_s
        max_bytes = self._config.max_bytes
        log.debug("adb %s", " ".join(full_args))
        try:
            proc = subprocess.Popen(  # noqa: S603 - list form, no shell, validated args
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
                close_fds=True,
            )
        except OSError as exc:
            raise AdbNotFound(
                f"adb not found: could not start adb ({type(exc).__name__})"
            ) from None

        out = bytearray()
        err = bytearray()
        over_cap = threading.Event()
        if proc.stdout is None or proc.stderr is None:  # pragma: no cover - PIPE was requested
            proc.kill()
            raise AdbCommandFailed("adb failed: could not capture output")
        readers = [
            threading.Thread(
                target=_drain, args=(proc.stdout, out, max_bytes, over_cap, proc), daemon=True
            ),
            threading.Thread(
                target=_drain, args=(proc.stderr, err, STDERR_MAX_BYTES, None, None), daemon=True
            ),
        ]
        for t in readers:
            t.start()

        try:
            returncode = proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            for t in readers:
                t.join(_JOIN_GRACE_S)
            log.info("adb %s timed out after %gs", full_args[:4], timeout_s)
            raise AdbTimeout(timeout_s) from None

        for t in readers:
            t.join(_JOIN_GRACE_S)

        return AdbResult(
            args=tuple(full_args),
            returncode=returncode,
            stdout=_decode(out),
            stderr=_decode(err),
            truncated=over_cap.is_set(),
        )


def _drain(
    stream: io.BufferedReader,
    buf: bytearray,
    limit: int,
    over_cap: threading.Event | None,
    proc: subprocess.Popen[bytes] | None,
) -> None:
    """Read `stream` into `buf` up to `limit` bytes. On overflow, flag it and stop adb."""
    try:
        while chunk := stream.read1(_READ_CHUNK):
            room = limit - len(buf)
            if len(chunk) > room:
                buf += chunk[: max(room, 0)]
                if over_cap is not None and proc is not None:
                    over_cap.set()
                    proc.kill()
                    return
                # stderr: keep draining but discard, so adb never blocks on a full pipe.
                continue
            buf += chunk
    except (OSError, ValueError):
        # Pipe closed under us after kill(); whatever was read is kept.
        return


def _decode(data: bytes | bytearray) -> str:
    return bytes(data).decode("utf-8", errors="replace").replace("\r\n", "\n")


# --- Error classification -----------------------------------------------------------


def check(result: AdbResult) -> AdbResult:
    """Return `result` if adb succeeded, else raise a specific AdbError."""
    if result.returncode == 0:
        return result
    raise classify_failure(result)


def classify_failure(result: AdbResult) -> AdbError:
    text = (result.stderr or result.stdout).strip()
    low = text.lower()
    if "unauthorized" in low:
        return Unauthorized(
            "device unauthorized: accept the USB debugging prompt on the device, then retry"
        )
    if "offline" in low:
        return DeviceNotReady("device offline: wait for it to boot or reconnect it, then retry")
    if "no devices/emulators found" in low:
        return NoDevice("no devices: start an emulator or connect a device")
    if "more than one device" in low:
        return AdbCommandFailed("multiple devices: pass serial (call list_devices)")
    if re.search(r"device .* not found", low):
        return NoDevice("device not found: call list_devices for connected serials")
    first = _first_line(text) or "no error output"
    return AdbCommandFailed(f"adb failed (exit {result.returncode}): {first}")


def _first_line(text: str, limit: int = 200) -> str:
    line = text.splitlines()[0] if text else ""
    line = "".join(ch for ch in line if ch.isprintable())
    return line[:limit]


# --- adb devices -l -----------------------------------------------------------------

_DEVICES_HEADER = "List of devices attached"
_KV_RE = re.compile(r"(product|model|device|transport_id|usb):(\S*)")


def parse_devices(text: str) -> list[Device]:
    """Parse `adb devices -l` output.

    Lines before the header (e.g. `* daemon not running; starting now ...`) are
    ignored, as are blank lines and lines starting with `*` after it.
    Example line:
        emulator-5554  device product:sdk_car_x86_64 model:Car device:emu64x transport_id:1
    """
    devices: list[Device] = []
    seen_header = False
    for raw in text.splitlines():
        line = raw.strip()
        if not seen_header:
            seen_header = line.startswith(_DEVICES_HEADER)
            continue
        if not line or line.startswith("*"):
            continue
        parts = line.split()
        serial, rest = parts[0], parts[1:]
        state_words: list[str] = []
        fields: dict[str, str] = {}
        for token in rest:
            m = _KV_RE.fullmatch(token)
            if m:
                fields[m.group(1)] = m.group(2)
            elif not fields:
                state_words.append(token)
        state = " ".join(state_words) or "unknown"
        if state.startswith("no permissions"):
            state = "no permissions"  # drop adb's long udev hint and URL
        devices.append(
            Device(
                serial=serial,
                state=state,
                model=fields.get("model") or None,
                product=fields.get("product") or None,
                device=fields.get("device") or None,
                transport_id=fields.get("transport_id") or None,
            )
        )
    if not seen_header and text.strip():
        raise AdbCommandFailed("adb failed: unexpected output from 'adb devices -l'")
    return devices


def list_devices(runner: AdbRunner) -> list[Device]:
    """Run `adb devices -l` and parse it."""
    return parse_devices(check(runner.run(["devices", "-l"])).stdout)


# --- Device resolution --------------------------------------------------------------


def resolve_serial(
    runner: AdbRunner, serial: str | None = None, default_serial: str | None = None
) -> str:
    """Pick the device a tool call targets.

    - `serial` given: validate it and require it to be connected and ready.
    - else `default_serial` (AAOS_ADB_MCP_SERIAL) given: the same.
    - else exactly one device in state `device`: use it.
    - otherwise raise an error that lists the options.
    """
    if serial is not None:
        return _require_ready(runner, validate_serial(serial))
    if default_serial is not None:
        return _require_ready(runner, validate_serial(default_serial, "AAOS_ADB_MCP_SERIAL"))

    devices = list_devices(runner)
    ready = [d.serial for d in devices if d.state == "device"]
    if len(ready) == 1:
        return ready[0]
    if len(ready) > 1:
        raise MultipleDevices(ready)
    unauthorized = [d.serial for d in devices if d.state == "unauthorized"]
    if unauthorized:
        raise Unauthorized(
            f"device unauthorized ({', '.join(unauthorized)}): "
            "accept the USB debugging prompt on the device, then retry"
        )
    if devices:
        states = ", ".join(f"{d.serial} is {d.state}" for d in devices)
        raise DeviceNotReady(f"no ready devices: {states}")
    raise NoDevice("no devices: start an emulator or connect a device")


def _require_ready(runner: AdbRunner, serial: str) -> str:
    devices = list_devices(runner)
    match = next((d for d in devices if d.serial == serial), None)
    if match is None:
        available = ", ".join(d.serial for d in devices) or "none"
        raise NoDevice(f"device {serial} not found; connected: {available}")
    if match.state == "unauthorized":
        raise Unauthorized(
            f"device unauthorized ({serial}): accept the USB debugging prompt, then retry"
        )
    if match.state != "device":
        raise DeviceNotReady(f"device {serial} is {match.state}")
    return serial
