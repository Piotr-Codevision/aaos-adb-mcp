"""Server registration: exactly the implemented tools, read-only, callable through MCP."""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

import anyio
import pytest
from mcp import Client

from aaos_adb_mcp import server as server_mod
from aaos_adb_mcp.allowlist import DUMPSYS_ALLOWLIST
from aaos_adb_mcp.config import Config
from aaos_adb_mcp.errors import AdbTimeout
from aaos_adb_mcp.tools import dumpsys, logcat, props
from tests.conftest import FakeAdbRunner

IMPLEMENTED = {"list_devices", "list_allowed_dumpsys_services"}
NOT_YET = {"logcat", "get_props", "dumpsys", "logcat_digest", "doctor"}

T = TypeVar("T")


def with_client(fake: FakeAdbRunner, fn: Callable[[Client], Awaitable[T]]) -> T:
    srv = server_mod.create_server(runner=fake, config=Config())

    async def go() -> T:
        async with Client(srv) as client:
            return await fn(client)

    return anyio.run(go)


async def _tools(client: Client) -> list[Any]:
    return (await client.list_tools()).tools


def test_registered_set_is_exactly_the_implemented_set(fake_adb: FakeAdbRunner) -> None:
    tools = with_client(fake_adb, _tools)
    names = [t.name for t in tools]
    assert len(names) == len(set(names)), "tool names must be unique"
    assert set(names) == IMPLEMENTED == set(server_mod.REGISTERED_TOOLS)
    assert NOT_YET.isdisjoint(names)


def test_descriptions_and_annotations(fake_adb: FakeAdbRunner) -> None:
    for tool in with_client(fake_adb, _tools):
        assert tool.description and len(tool.description) > 40, tool.name
        assert tool.title, tool.name
        assert tool.annotations is not None
        assert tool.annotations.read_only_hint is True, tool.name
        assert tool.annotations.open_world_hint is False, tool.name
        assert tool.output_schema is not None, tool.name


def test_wire_format_uses_read_only_hint(fake_adb: FakeAdbRunner) -> None:
    tools = with_client(fake_adb, _tools)
    wire = tools[0].model_dump(by_alias=True, exclude_none=True, mode="json")
    assert wire["annotations"]["readOnlyHint"] is True


def test_m2_tools_take_no_parameters(fake_adb: FakeAdbRunner) -> None:
    for tool in with_client(fake_adb, _tools):
        assert tool.input_schema.get("properties", {}) == {}, tool.name


def test_instructions_only_name_registered_tools() -> None:
    text = server_mod.INSTRUCTIONS
    for name in NOT_YET:
        # "dumpsys services" in prose is fine; naming an unregistered tool is not.
        assert not re.search(rf"\b{re.escape(name)}\b(?! services)", text), name
    for name in IMPLEMENTED:
        assert name in text
    assert "read-only" in text.lower()


def test_server_name_and_instructions(fake_adb: FakeAdbRunner) -> None:
    srv = server_mod.create_server(runner=fake_adb, config=Config())
    assert srv.name == "aaos-adb"
    assert srv.instructions == server_mod.INSTRUCTIONS


def test_call_list_devices(fake_adb: FakeAdbRunner) -> None:
    fake_adb.devices("adb_devices_one.txt")

    async def call(client: Client) -> Any:
        return await client.call_tool("list_devices", {})

    result = with_client(fake_adb, call)
    assert result.is_error is False
    assert result.structured_content == {
        "devices": [
            {
                "serial": "emulator-5554",
                "state": "device",
                "model": "Synthetic_Car",
                "product": "synthetic_car_x86_64",
                "device": "synthetic_car64",
                "transport_id": "1",
            }
        ]
    }
    assert len(result.content) == 1
    assert '"emulator-5554"' in result.content[0].text


@pytest.mark.parametrize(
    ("setup", "message"),
    [
        (lambda f: f.add(["devices", "-l"], raises=AdbTimeout(15)), "timed out after 15 s"),
        (
            lambda f: f.add(["devices", "-l"], stderr="error: device unauthorized.", returncode=1),
            "device unauthorized",
        ),
    ],
)
def test_adb_errors_become_short_tool_errors(
    fake_adb: FakeAdbRunner, setup: Callable[[FakeAdbRunner], object], message: str
) -> None:
    setup(fake_adb)

    async def call(client: Client) -> Any:
        return await client.call_tool("list_devices", {})

    result = with_client(fake_adb, call)
    assert result.is_error is True
    text = result.content[0].text
    assert message in text
    assert "Traceback" not in text
    assert len(text) < 200


def test_unexpected_exceptions_do_not_leak_details(fake_adb: FakeAdbRunner) -> None:
    fake_adb.add(["devices", "-l"], raises=RuntimeError("secret internal detail"))

    async def call(client: Client) -> Any:
        return await client.call_tool("list_devices", {})

    result = with_client(fake_adb, call)
    assert result.is_error is True
    assert "secret internal detail" not in result.content[0].text
    assert "Traceback" not in result.content[0].text


def test_call_list_allowed_dumpsys_services_makes_no_adb_call(fake_adb: FakeAdbRunner) -> None:
    async def call(client: Client) -> Any:
        return await client.call_tool("list_allowed_dumpsys_services", {})

    result = with_client(fake_adb, call)
    assert result.is_error is False
    services = result.structured_content["services"]
    assert [s["name"] for s in services] == list(DUMPSYS_ALLOWLIST)
    for s in services:
        assert s["note"] and "\n" not in s["note"]
        assert 0 < s["max_chars"] <= 100_000
    assert fake_adb.calls == []


def test_unknown_tool_is_refused(fake_adb: FakeAdbRunner) -> None:
    async def call(client: Client) -> Any:
        return await client.call_tool("logcat", {})

    result = with_client(fake_adb, call)
    assert result.is_error is True


def test_unregistered_stubs_are_not_implemented(fake_adb: FakeAdbRunner) -> None:
    cfg = Config()
    with pytest.raises(NotImplementedError):
        logcat.logcat(fake_adb, cfg)
    with pytest.raises(NotImplementedError):
        props.get_props(fake_adb, cfg)
    with pytest.raises(NotImplementedError):
        dumpsys.dumpsys(fake_adb, cfg, "activity")
    assert fake_adb.calls == []
