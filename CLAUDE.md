# CLAUDE.md: aaos-adb-mcp

Read-only MCP server (Python, stdio) for inspecting Android Automotive (AAOS)
emulators and devices over adb. The full plan is in `docs/PROJECT_BRIEF.md`.

## Hard rules (from the brief, section 2)

1. **Read-only invariant.** No tool may change device state. **Never add write tools.**
   Adding one needs an explicit decision by the owner.
2. **No shell strings.** `subprocess` with an argument list, never `shell=True`.
3. **adb pitfall:** `adb shell ...` and `adb logcat ...` pass their arguments to the
   *device* shell, which interprets them. Every value that reaches the device command
   line must pass a validator in `validation.py` (strict allowlist or regex). Prefer
   host-side filtering over device-side arguments.
4. **Bounded output everywhere:** byte cap while reading adb output, character cap
   on returned text, timeout on every call. Limits live only in `config.py`.
5. **Redaction on by default.** No tool parameter can turn it off. The env var
   `AAOS_ADB_MCP_ALLOW_UNREDACTED=1` is for the human only.
6. **stdout belongs to the MCP protocol.** Log to stderr. Never `print()` (ruff T20 enforces it).
7. **Clear errors** a model can act on ("adb not found", "no devices",
   "multiple devices: pass serial (...)", "device unauthorized", "timed out after 15 s").
   No stack traces in tool results. Raise `AdbError` subclasses from `errors.py`;
   `server.py` converts them to the SDK's `ToolError`.
8. **Testable without a device:** adb sits behind `AdbRunner`; tests use `FakeAdbRunner`
   (`tests/conftest.py`) fed from `tests/fixtures`.
9. **Never commit real logs.** Fixtures are synthetic or captured from an emulator only.
   No real device serials, tokens or company data.

Also:
- Only fully implemented **and tested** tools are registered (`server.REGISTERED_TOOLS`).
  Stubs for later milestones raise `NotImplementedError` and stay unregistered.
- **Ask the owner before extending an allowlist** (`allowlist.py`). It is a code change,
  never a runtime option.
- No generic shell tool, UI automation, network calls, or calls to the Claude API.
- Do not create or push to a GitHub remote, publish to PyPI, or change repo settings.
- Do not guess AAOS commands or property names: mark them **VERIFY** and check on the emulator.

## SDK notes (mcp 2.x, verified on 2.3.0)

- `FastMCP` is now `MCPServer`: `from mcp.server.mcpserver import MCPServer`.
  `mcp.server.fastmcp` raises `ModuleNotFoundError` on purpose.
- Annotations: `from mcp.types import ToolAnnotations`; fields are snake_case
  (`read_only_hint=True`) and go on the wire as `readOnlyHint`.
- Structured output: `structured_output=True` with a dataclass return type.
- Only `ToolError` messages reach the model; other exceptions become a generic
  "Error executing tool X".
- In-process testing: `async with mcp.Client(server) as c: ...`.

## Commands

```sh
make install       # create .venv and install -e '.[dev]'
make check         # ruff check + ruff format --check + pytest
make format        # ruff fix + format
make test          # pytest only
make test-emulator # tests marked emulator (needs a running AAOS emulator)
make inspect       # MCP Inspector UI against the server (Node.js required)
make inspect-cli   # Inspector CLI: list tools without a browser
make run           # run the server on stdio
```

## Milestones

| # | Scope | Status |
|---|---|---|
| M0 | Scaffolding, CI, docs stubs | done |
| M1 | config, errors, validation, allowlist, adb runner, FakeAdbRunner | done |
| M2 | server, `list_devices`, `list_allowed_dumpsys_services` | done |
| M3 | `logs/` module, redaction, `logcat` tool | stubs only |
| M4 | `get_props`, `dumpsys` | stubs only |
| M5 | docs complete, captured example session | not started |
| M6 | optional logcat-digest integration | not started |
