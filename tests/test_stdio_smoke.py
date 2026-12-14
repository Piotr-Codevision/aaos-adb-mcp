"""Start `python -m aaos_adb_mcp` as a subprocess and talk MCP over stdio.

adb is the fake executable from conftest, so no device is needed. This also
proves nothing but protocol messages is written to stdout.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import anyio
from mcp import Client
from mcp.client.stdio import StdioServerParameters

from tests.conftest import FIXTURES


def test_stdio_list_tools_and_call(fake_adb_path: Path) -> None:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "ADB_PATH": str(fake_adb_path),
        "FAKE_ADB_DEVICES_FILE": str(FIXTURES / "adb_devices_multi.txt"),
    }
    params = StdioServerParameters(command=sys.executable, args=["-m", "aaos_adb_mcp"], env=env)

    async def go() -> tuple[list[str], dict]:
        async with Client(params, read_timeout_seconds=20) as client:
            names = sorted(t.name for t in (await client.list_tools()).tools)
            result = await client.call_tool("list_devices", {})
            assert result.is_error is False
            return names, result.structured_content

    names, content = anyio.run(go)
    assert names == ["list_allowed_dumpsys_services", "list_devices"]
    assert [d["serial"] for d in content["devices"]] == [
        "emulator-5554",
        "emulator-5556",
        "192.0.2.10:5555",
    ]
