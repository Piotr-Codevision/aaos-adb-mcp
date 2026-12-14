"""SubprocessAdbRunner against a fake adb executable: argv, timeout, byte cap, errors."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from aaos_adb_mcp.adb import AdbResult, SubprocessAdbRunner, check, classify_failure
from aaos_adb_mcp.config import Config
from aaos_adb_mcp.errors import (
    AdbCommandFailed,
    AdbNotFound,
    AdbTimeout,
    DeviceNotReady,
    InvalidArgument,
    NoDevice,
    Unauthorized,
)


def runner(adb: Path, **overrides: object) -> SubprocessAdbRunner:
    return SubprocessAdbRunner(Config(**overrides), adb_path=str(adb))  # type: ignore[arg-type]


def test_success(fake_adb_path: Path) -> None:
    result = runner(fake_adb_path).run(["devices", "-l"])
    assert result.returncode == 0
    assert "List of devices attached" in result.stdout
    assert result.truncated is False
    assert result.args == ("devices", "-l")


def test_arguments_are_passed_literally_without_a_shell(fake_adb_path: Path) -> None:
    hostile = ["echo-args", "a; id", "$(reboot)", "`id`", "x && y", "*", "a\nb"]
    result = runner(fake_adb_path).run(hostile, serial="emulator-5554")
    assert json.loads(result.stdout) == ["-s", "emulator-5554", *hostile]


def test_serial_is_validated_before_spawn(fake_adb_path: Path, tmp_path: Path) -> None:
    with pytest.raises(InvalidArgument, match=r"^invalid serial"):
        runner(fake_adb_path).run(["echo-args"], serial="emulator-5554 && touch /tmp/x")


@pytest.mark.parametrize("bad", ["a\x00b", 5, None])
def test_non_string_or_nul_args_rejected(fake_adb_path: Path, bad: object) -> None:
    with pytest.raises(InvalidArgument, match=r"^invalid adb argument"):
        runner(fake_adb_path).run(["echo-args", bad])  # type: ignore[list-item]


def test_nonzero_exit_is_returned_not_raised(fake_adb_path: Path) -> None:
    result = runner(fake_adb_path).run(["fail"])
    assert result.returncode == 1
    assert result.stderr.startswith("error: something broke")
    with pytest.raises(AdbCommandFailed, match=r"^adb failed \(exit 1\): error: something broke$"):
        check(result)


def test_unauthorized_exit_maps_to_unauthorized(fake_adb_path: Path) -> None:
    with pytest.raises(Unauthorized, match=r"^device unauthorized"):
        check(runner(fake_adb_path).run(["unauthorized"]))


def test_timeout(fake_adb_path: Path) -> None:
    start = time.monotonic()
    with pytest.raises(AdbTimeout, match=r"^timed out after 0.5 s$"):
        runner(fake_adb_path, timeout_s=0.5).run(["sleep"])
    assert time.monotonic() - start < 10


def test_byte_cap_stops_adb_and_flags_truncation(fake_adb_path: Path) -> None:
    start = time.monotonic()
    result = runner(fake_adb_path, max_bytes=100_000, timeout_s=20).run(["flood"])
    assert result.truncated is True
    assert len(result.stdout.encode()) == 100_000
    assert set(result.stdout) == {"x"}
    assert time.monotonic() - start < 10


def test_crlf_normalised(fake_adb_path: Path) -> None:
    assert runner(fake_adb_path).run(["crlf"]).stdout == "a\nb\n"


def test_adb_missing_file(tmp_path: Path) -> None:
    with pytest.raises(AdbNotFound, match=r"^adb not found"):
        runner(tmp_path / "no-such-adb").run(["devices"])


def test_adb_not_executable(tmp_path: Path) -> None:
    adb = tmp_path / "adb"
    adb.write_text("not a program")
    with pytest.raises(AdbNotFound, match=r"^adb not found"):
        runner(adb).run(["devices"])


def test_adb_autodetect_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for var in ("ADB_PATH", "ANDROID_HOME", "ANDROID_SDK_ROOT"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(AdbNotFound, match=r"^adb not found"):
        SubprocessAdbRunner(Config()).run(["devices"])


def _failed(stderr: str, code: int = 1) -> AdbResult:
    return AdbResult(args=("x",), returncode=code, stdout="", stderr=stderr)


@pytest.mark.parametrize(
    ("stderr", "error", "message"),
    [
        ("error: device unauthorized.\nhint", Unauthorized, "device unauthorized"),
        ("error: device offline", DeviceNotReady, "device offline"),
        ("error: no devices/emulators found", NoDevice, "no devices"),
        ("adb: device 'emulator-5560' not found", NoDevice, "device not found"),
        ("error: more than one device/emulator", AdbCommandFailed, "multiple devices"),
        ("weird\x1b[31m failure\nmore", AdbCommandFailed, "adb failed (exit 1): weird[31m failure"),
        ("", AdbCommandFailed, "adb failed (exit 1): no error output"),
    ],
)
def test_classify_failure(stderr: str, error: type[Exception], message: str) -> None:
    exc = classify_failure(_failed(stderr))
    assert type(exc) is error
    assert str(exc).startswith(message)


def test_check_passes_success_through() -> None:
    ok = AdbResult(args=("x",), returncode=0, stdout="out", stderr="")
    assert check(ok) is ok
