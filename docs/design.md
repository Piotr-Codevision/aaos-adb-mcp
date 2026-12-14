# Design

Status: describes milestones M0-M2 as built. Sections for M3/M4 are plans.

## Modules

| Module | Role |
|---|---|
| `config.py` | Environment variables, limits and defaults. The only place limits are defined. |
| `errors.py` | `AdbError` hierarchy with short, model-actionable messages. No SDK dependency. |
| `validation.py` | Validators for every value that may reach a device command line. |
| `allowlist.py` | `DUMPSYS_ALLOWLIST`, `LOGCAT_BUFFERS`, `LOGCAT_PRIORITIES`. |
| `adb.py` | `AdbRunner` protocol, `SubprocessAdbRunner`, failure classification, `adb devices -l` parsing, device resolution. |
| `models.py` | Dataclasses returned by tools. The SDK derives output schemas from them. |
| `server.py` | `MCPServer` instance, instructions, tool registration, `AdbError` → `ToolError`, `main()`. |
| `tools/` | One module per tool: plain functions that take an `AdbRunner`. |
| `logs/`, `redact.py` | M3. Typed stubs for now. |

## Data flow (one tool call)

```
MCP client ──stdio──> MCPServer ──> tool wrapper (AdbError → ToolError)
                                      └─> tools/<tool>.py
                                            ├─ validation.py   (arguments)
                                            ├─ adb.resolve_serial()
                                            └─ AdbRunner.run([...])  ── list argv, timeout, byte cap ──> adb
                                      <── dataclass result (structured output + one JSON text block)
```

Sync tool functions run in a worker thread (the SDK uses `anyio.to_thread`), so
a blocking adb call does not stall the stdio loop.

## adb runner

`SubprocessAdbRunner.run(args, serial=None)`:

- finds adb lazily (`ADB_PATH`, then `ANDROID_HOME`/`ANDROID_SDK_ROOT` `platform-tools`,
  then `PATH`), so the server starts even when adb is missing and reports "adb not found"
  on the first call;
- validates `serial` again and rejects non-string or NUL-containing arguments;
- runs `Popen([adb, (-s serial), *args], shell=False, stdin=DEVNULL)`;
- drains stdout in a reader thread up to `max_bytes`. When the cap is exceeded it kills
  adb and returns what was read with `truncated=True`. stderr is drained up to 64 KB;
- waits up to `timeout_s`, then kills adb and raises `AdbTimeout`;
- returns any exit status. `check()` and `classify_failure()` turn a nonzero exit into
  `Unauthorized`, `DeviceNotReady`, `NoDevice` or `AdbCommandFailed`.

## Device resolution

1. `serial` argument given: validate it, then require it in `adb devices -l` with state `device`.
2. Otherwise `AAOS_ADB_MCP_SERIAL`, handled the same way.
3. Otherwise, exactly one device in state `device` is used. With several ready devices
   the error lists them. With none, the error says whether devices are unauthorized,
   not ready, or absent.

## Limits

| Limit | Default | Where |
|---|---|---|
| adb timeout | 15 s (max 60) | `config.DEFAULT_TIMEOUT_S` |
| stdout bytes read | 2,000,000 (max 20,000,000) | `config.DEFAULT_MAX_BYTES` |
| returned characters | 30,000 (hard max 100,000) | `config.DEFAULT_MAX_CHARS` (enforced from M3) |
| logcat lines | 200 (1-2000) | `config.LOGCAT_*` (M3) |
| tags | at most 10 | `config.LOGCAT_MAX_TAGS` |
| getprop items | 100 (max 300) | `config.PROPS_*` (M4) |
| dumpsys characters | 20,000, per-service caps | `allowlist.py` (M4) |

## SDK choice

`mcp` 2.x (verified on 2.3.0). FastMCP is now `mcp.server.mcpserver.MCPServer`.
Tools are registered with `ToolAnnotations(read_only_hint=True, idempotent_hint=True,
open_world_hint=False)` and `structured_output=True`. Results are wrapper dataclasses
(`DeviceList`, `AllowedServiceList`), so even an empty list produces one JSON text block
for clients that ignore `structuredContent`.

## Planned (M3/M4)

- `logs/pipeline.py`: `LogPipeline.process(raw_text, options) -> ProcessedLog`, with a
  built-in implementation. This is the seam for an optional logcat-digest adapter (brief section 6).
- `logcat`, `get_props`, `dumpsys`: see the brief, sections 5.3-5.5.
