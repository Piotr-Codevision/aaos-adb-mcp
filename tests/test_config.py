"""config.py: defaults, parsing, clamping, adb autodetection."""

from __future__ import annotations

import stat
from pathlib import Path

import pytest

from aaos_adb_mcp import config
from aaos_adb_mcp.config import Config, find_adb, load_config
from aaos_adb_mcp.errors import AdbNotFound, ConfigError


def test_defaults() -> None:
    c = load_config({})
    assert c == Config()
    assert c.timeout_s == 15
    assert c.max_chars == 30_000
    assert c.max_bytes == 2_000_000
    assert c.allow_unredacted is False
    assert c.enable_digest is False
    assert c.adb_path is None
    assert c.default_serial is None


def test_values_are_read() -> None:
    c = load_config(
        {
            "ADB_PATH": "/opt/adb",
            "AAOS_ADB_MCP_SERIAL": "emulator-5556",
            "AAOS_ADB_MCP_TIMEOUT_S": "5",
            "AAOS_ADB_MCP_MAX_CHARS": "5000",
            "AAOS_ADB_MCP_MAX_BYTES": "100000",
            "AAOS_ADB_MCP_ALLOW_UNREDACTED": "1",
            "AAOS_ADB_MCP_ENABLE_DIGEST": "true",
        }
    )
    assert c == Config("/opt/adb", "emulator-5556", 5.0, 5000, 100_000, True, True)


@pytest.mark.parametrize(
    ("var", "attr", "maximum"),
    [
        ("AAOS_ADB_MCP_TIMEOUT_S", "timeout_s", config.MAX_TIMEOUT_S),
        ("AAOS_ADB_MCP_MAX_CHARS", "max_chars", config.HARD_MAX_CHARS),
        ("AAOS_ADB_MCP_MAX_BYTES", "max_bytes", config.HARD_MAX_BYTES),
    ],
)
def test_above_hard_max_is_clamped(var: str, attr: str, maximum: float) -> None:
    assert getattr(load_config({var: str(int(maximum) * 10)}), attr) == maximum


@pytest.mark.parametrize(
    ("var", "value"),
    [
        ("AAOS_ADB_MCP_TIMEOUT_S", "abc"),
        ("AAOS_ADB_MCP_TIMEOUT_S", "0"),
        ("AAOS_ADB_MCP_TIMEOUT_S", "nan"),
        ("AAOS_ADB_MCP_MAX_CHARS", "1.5"),
        ("AAOS_ADB_MCP_MAX_CHARS", "-1"),
        ("AAOS_ADB_MCP_MAX_BYTES", "10"),
        ("AAOS_ADB_MCP_ALLOW_UNREDACTED", "maybe"),
    ],
)
def test_invalid_values_raise(var: str, value: str) -> None:
    with pytest.raises(ConfigError, match=var):
        load_config({var: value})


@pytest.mark.parametrize("value", ["", "0", "false", "no", "off"])
def test_flag_off(value: str) -> None:
    assert load_config({"AAOS_ADB_MCP_ALLOW_UNREDACTED": value}).allow_unredacted is False


def _exe(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def test_find_adb_prefers_adb_path(tmp_path: Path) -> None:
    adb = _exe(tmp_path / "custom" / "adb")
    other = _exe(tmp_path / "sdk" / "platform-tools" / "adb")
    env = {"ANDROID_HOME": str(tmp_path / "sdk"), "PATH": str(other.parent)}
    assert find_adb(Config(adb_path=str(adb)), env) == str(adb)


def test_find_adb_bad_adb_path(tmp_path: Path) -> None:
    with pytest.raises(AdbNotFound, match="ADB_PATH"):
        find_adb(Config(adb_path=str(tmp_path / "missing")), {})


def test_find_adb_android_home_then_sdk_root(tmp_path: Path) -> None:
    sdk_root = _exe(tmp_path / "root" / "platform-tools" / "adb")
    assert find_adb(Config(), {"ANDROID_SDK_ROOT": str(tmp_path / "root")}) == str(sdk_root)
    home = _exe(tmp_path / "home" / "platform-tools" / "adb")
    env = {"ANDROID_HOME": str(tmp_path / "home"), "ANDROID_SDK_ROOT": str(tmp_path / "root")}
    assert find_adb(Config(), env) == str(home)


def test_find_adb_path(tmp_path: Path) -> None:
    adb = _exe(tmp_path / "bin" / "adb")
    assert find_adb(Config(), {"PATH": str(adb.parent)}) == str(adb)


def test_find_adb_not_found(tmp_path: Path) -> None:
    with pytest.raises(AdbNotFound, match=r"^adb not found"):
        find_adb(Config(), {"PATH": str(tmp_path)})
