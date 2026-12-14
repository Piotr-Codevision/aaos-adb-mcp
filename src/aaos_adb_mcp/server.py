"""MCP server: instance, instructions, tool registration and main().

SDK: mcp 2.x, where FastMCP was renamed to MCPServer (mcp.server.mcpserver).
Verified against mcp 2.3.0:
- `ToolAnnotations(read_only_hint=...)` is sent as `readOnlyHint`;
- `structured_output=True` on a function returning a dataclass publishes an
  outputSchema and also sends the object as one JSON text block (a bare list
  would be wrapped in {"result": ...} and an empty list sends no text at all);
- only `ToolError` messages reach the model; any other exception becomes a
  generic "Error executing tool X" plus a traceback on stderr. So every
  AdbError is converted to ToolError at the tool boundary below.

Only fully implemented and tested tools are registered (REGISTERED_TOOLS).
stdout belongs to the MCP protocol: logging goes to stderr, never print().
"""

from __future__ import annotations

import functools
import logging
import sys
from collections.abc import Callable
from typing import ParamSpec, TypeVar

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from . import __version__
from .adb import AdbRunner, SubprocessAdbRunner
from .config import ENV_ALLOW_UNREDACTED, Config, load_config
from .errors import AdbError, ConfigError
from .models import AllowedServiceList, DeviceList
from .tools import allowed, devices

log = logging.getLogger(__name__)

SERVER_NAME = "aaos-adb"

# Keep in step with the registered tools: name only tools that are registered
# (tests/test_server_registration.py checks this). Extend in M3/M4.
INSTRUCTIONS = """\
Read-only inspection of Android Automotive (AAOS) emulators and devices over adb.
No tool changes device state, and there is no generic shell.
Output is bounded and sensitive values are redacted.

Call list_devices first. When more than one device is ready, pass its serial to
device tools. Call list_allowed_dumpsys_services to see which dumpsys services
this server permits; other names are refused.
"""

REGISTERED_TOOLS: tuple[str, ...] = (devices.NAME, allowed.NAME)

READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    idempotent_hint=True,
    open_world_hint=False,
)

P = ParamSpec("P")
R = TypeVar("R")


def _tool_errors(fn: Callable[P, R]) -> Callable[P, R]:
    """Turn AdbError into ToolError so the short message reaches the model."""

    @functools.wraps(fn)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return fn(*args, **kwargs)
        except AdbError as exc:
            raise ToolError(str(exc)) from None

    return wrapper


def create_server(runner: AdbRunner | None = None, config: Config | None = None) -> MCPServer:
    """Build the server. Tests pass a FakeAdbRunner; main() uses the real one."""
    config = config if config is not None else load_config()
    runner = runner if runner is not None else SubprocessAdbRunner(config)

    server = MCPServer(SERVER_NAME, instructions=INSTRUCTIONS, version=__version__)

    def list_devices() -> DeviceList:
        return devices.list_devices(runner)

    def list_allowed_dumpsys_services() -> AllowedServiceList:
        return allowed.list_allowed_dumpsys_services()

    server.add_tool(
        _tool_errors(list_devices),
        name=devices.NAME,
        title=devices.TITLE,
        description=devices.DESCRIPTION,
        annotations=READ_ONLY,
        structured_output=True,
    )
    server.add_tool(
        _tool_errors(list_allowed_dumpsys_services),
        name=allowed.NAME,
        title=allowed.TITLE,
        description=allowed.DESCRIPTION,
        annotations=READ_ONLY,
        structured_output=True,
    )
    return server


def main() -> None:
    """Entry point: stdio transport only."""
    # Configure the root logger on stderr before the SDK does (its basicConfig is then a no-op).
    logging.basicConfig(
        stream=sys.stderr, level=logging.INFO, format="%(levelname)s %(name)s: %(message)s"
    )
    try:
        config = load_config()
    except ConfigError as exc:
        log.error("configuration error: %s", exc)
        sys.exit(2)
    if config.allow_unredacted:
        log.warning("%s is set: redaction is OFF for this server process", ENV_ALLOW_UNREDACTED)
    log.info("%s %s starting on stdio (read-only)", SERVER_NAME, __version__)
    create_server(config=config).run("stdio")
