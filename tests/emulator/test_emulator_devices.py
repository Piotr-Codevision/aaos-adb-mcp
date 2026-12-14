"""Tests against a real AAOS emulator. Skipped unless `pytest --emulator` (make test-emulator)."""

from __future__ import annotations

import pytest

from aaos_adb_mcp.adb import SubprocessAdbRunner, list_devices, resolve_serial
from aaos_adb_mcp.config import load_config

pytestmark = pytest.mark.emulator


def test_real_adb_lists_a_ready_emulator() -> None:
    config = load_config()
    runner = SubprocessAdbRunner(config)
    devices = list_devices(runner)
    ready = [d for d in devices if d.state == "device"]
    assert ready, f"no ready device; adb reported: {[(d.serial, d.state) for d in devices]}"
    serial = resolve_serial(runner, None, config.default_serial)
    assert serial in {d.serial for d in ready}
