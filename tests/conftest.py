"""Shared fixtures: FakeAdbRunner (no device needed) and a fake adb executable."""

from __future__ import annotations

import stat
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest

from aaos_adb_mcp.adb import AdbResult

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


class FakeAdbRunner:
    """AdbRunner fed with canned responses. Unexpected calls fail the test."""

    def __init__(self) -> None:
        self._responses: dict[tuple[str | None, tuple[str, ...]], AdbResult | Exception] = {}
        self.calls: list[tuple[str | None, tuple[str, ...]]] = []

    def add(
        self,
        args: Sequence[str],
        stdout: str = "",
        *,
        serial: str | None = None,
        stderr: str = "",
        returncode: int = 0,
        truncated: bool = False,
        raises: Exception | None = None,
    ) -> FakeAdbRunner:
        key = (serial, tuple(args))
        self._responses[key] = raises or AdbResult(
            args=tuple(args),
            returncode=returncode,
            stdout=stdout,
            stderr=stderr,
            truncated=truncated,
        )
        return self

    def devices(self, fixture: str) -> FakeAdbRunner:
        """Shortcut: answer `adb devices -l` with a fixture file."""
        return self.add(["devices", "-l"], load_fixture(fixture))

    def run(self, args: Sequence[str], *, serial: str | None = None) -> AdbResult:
        key = (serial, tuple(args))
        self.calls.append(key)
        if key not in self._responses:
            raise AssertionError(f"unexpected adb call: serial={serial!r} args={list(args)!r}")
        response = self._responses[key]
        if isinstance(response, Exception):
            raise response
        return response


@pytest.fixture
def fake_adb() -> FakeAdbRunner:
    return FakeAdbRunner()


# A stand-in adb executable for tests of the real subprocess path.
# Behaviour is chosen by the first argument (after an optional `-s <serial>`).
FAKE_ADB_SOURCE = """\
import json, os, sys, time
args = sys.argv[1:]
if args[:1] == ["-s"]:
    args = args[2:]
cmd = args[0] if args else ""
if cmd == "devices":
    sys.stdout.write(open(os.environ["FAKE_ADB_DEVICES_FILE"]).read())
elif cmd == "echo-args":
    sys.stdout.write(json.dumps(sys.argv[1:]))
elif cmd == "fail":
    sys.stderr.write("error: something broke\\nsecond line\\n")
    sys.exit(1)
elif cmd == "unauthorized":
    sys.stderr.write("error: device unauthorized.\\n")
    sys.exit(1)
elif cmd == "sleep":
    time.sleep(30)
elif cmd == "flood":
    chunk = "x" * 65536
    while True:
        sys.stdout.write(chunk)
        sys.stdout.flush()
elif cmd == "crlf":
    sys.stdout.buffer.write(b"a\\r\\nb\\r\\n")
else:
    sys.stderr.write("unknown fake command\\n")
    sys.exit(3)
"""


@pytest.fixture
def fake_adb_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Path to an executable fake adb; `adb devices` answers with adb_devices_one.txt."""
    script = tmp_path / "adb"
    script.write_text(f"#!{sys.executable}\n{FAKE_ADB_SOURCE}", encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("FAKE_ADB_DEVICES_FILE", str(FIXTURES / "adb_devices_one.txt"))
    return script


# --- emulator marker: skipped unless --emulator is given -----------------------------


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--emulator",
        action="store_true",
        default=False,
        help="run tests marked emulator (needs a running AAOS emulator)",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if config.getoption("--emulator"):
        return
    skip = pytest.mark.skip(reason="needs an AAOS emulator; run with --emulator")
    for item in items:
        if "emulator" in item.keywords:
            item.add_marker(skip)
