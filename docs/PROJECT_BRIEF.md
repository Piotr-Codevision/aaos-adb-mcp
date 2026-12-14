# aaos-adb-mcp: project brief and skeleton specification
 
Audience: a Claude Code session that will create the repository skeleton.
Owner: Piotr (GitHub: Piotr-Codevision). Planned for week 7 of a personal AI learning plan (14-17 Dec 2026); this is portfolio project 1.
Status of this document: a plan. Items marked **VERIFY** are assumptions that must be checked (docs, installed SDK version, or a real AAOS emulator) before being relied on. Items marked **VERIFIED** were checked; the note says how and when. Do not invent AAOS commands or property names.

Revision 2 (14 Dec 2026, after M0-M2): corrected the MCP SDK API (section 3), recorded decisions made while building the skeleton, and closed gaps in error handling, configuration parsing, device resolution and output caps. The code is the reference for anything implemented; `CLAUDE.md` carries the rules for future sessions.
 
---
 
## 1. What this project is
 
`aaos-adb-mcp` is a **read-only MCP server** (Python, stdio transport) that lets an MCP client such as Claude Code inspect an Android Automotive OS (AAOS) emulator or device over `adb`: list devices, read bounded and redacted logcat, read system properties, and read selected `dumpsys` services.
 
Target workflow: a developer working on AAOS asks Claude Code "why did the media app crash a minute ago?" and Claude Code calls the server's tools itself, instead of the developer copy-pasting terminal output.
 
### Why it exists (differentiation)
Generic adb MCP servers already exist (reviewed 14 Dec 2026):
- FlashZ/adb-mcp: about 90 tools, Python, stdio, MIT. Many write tools (root, remount, set_prop, install, delete_file, ...). `run_shell` is opt-in via `ADB_MCP_ALLOW_SHELL=1`. No AAOS knowledge in the README. Logcat limits are undocumented.
- iksnerd/adb-mcp: roughly 73-81 tools (their docs disagree), aimed at mobile app development (Gradle, UI automation, biometrics, emulator controls). Logcat has `since`, `priority`, `tags`, a default tail of 500 lines for streaming, and opt-in `redact`. No generic shell, no AAOS.
 
This project deliberately does **less**:
1. **AAOS-specific**: knows which services and properties matter on automotive builds.
2. **Read-only by construction**: no write tools, no generic shell, strict allowlists.
3. **Context-frugal**: every tool has hard output limits; logs are collapsed and redacted before they reach the model.
4. **Secure by default**: redaction on and not switchable by the model.
 
### Non-goals (do not build these)
UI automation, screenshots, input events, APK install/uninstall, file push/pull, port forwarding, Gradle, root/remount, setting properties, a generic `adb shell` tool, calling the Claude API from inside the server, publishing to PyPI.
 
---
 
## 2. Design principles (hard rules, also copy into CLAUDE.md)
 
1. **Read-only invariant.** No tool may change device state. Adding a write tool requires an explicit decision by the owner.
2. **No shell strings.** Host side: `subprocess` with an argument list, never `shell=True`.
3. **Important adb pitfall:** `adb shell ...` and `adb logcat ...` pass their arguments to the *device* shell, which interprets them. Therefore every value that reaches the device command line must be validated against a strict allowlist or regex (see section 5). Prefer host-side filtering over device-side arguments whenever possible.
4. **Bounded output everywhere**: byte cap while reading adb output, a character cap on what is returned, a timeout on every call.
5. **Redaction on by default**, and no tool parameter can turn it off. An environment variable opt-out exists for the human only.
6. **stdout belongs to the MCP protocol.** All logging goes to stderr. Never `print()`.
7. **Clear errors** that a model can act on: "adb not found", "no devices", "multiple devices: pass serial (emulator-5554, ...)", "device unauthorized", "timed out after 15 s". No stack traces in tool results. Error messages name the invalid field but never echo the rejected value.
8. **Testable without a device**: adb is behind an interface (`AdbRunner`) with a fake implementation fed from fixtures.
9. **No real or company logs** in the repository. Fixtures are synthetic or captured from an emulator only.
 
---
 
## 3. Tech stack
 
- Python >= 3.11 (same as the sibling project logcat-digest).
- Official MCP Python SDK (`mcp` on PyPI), pinned `mcp>=2.3,<3`. **VERIFIED on mcp 2.3.0 (14 Dec 2026):**
  - FastMCP was renamed in mcp 2.x: `from mcp.server.mcpserver import MCPServer`. `mcp.server.fastmcp` deliberately raises `ModuleNotFoundError`. API: `MCPServer(name, instructions=..., version=...)`, `add_tool(fn, name=, title=, description=, annotations=, structured_output=)`, `run("stdio")`.
  - Annotations: `from mcp.types import ToolAnnotations`, snake_case fields (`read_only_hint=True`), sent on the wire as `readOnlyHint`.
  - Structured output: `structured_output=True` with a dataclass return type publishes an `outputSchema`; the object is also sent as one JSON text block. A bare `list[...]` return is wrapped as `{"result": [...]}` and an empty list sends no text block at all, so tools return wrapper dataclasses instead.
  - Errors: only `mcp.server.mcpserver.exceptions.ToolError` messages reach the model. Any other exception becomes a generic "Error executing tool X" plus a traceback on stderr.
  - Sync tool functions run in a worker thread (`anyio.to_thread`), so a blocking `subprocess` call does not stall the stdio loop.
  - Testing: `mcp.Client(server)` connects in-process; `mcp.Client(StdioServerParameters(...))` drives a real stdio subprocess.
  - The SDK requires Python >= 3.10. CI covers 3.11 and 3.12; the skeleton was developed on 3.14.
- Dev tools: `pytest`, `ruff` (lint and format). Build backend: `hatchling` (or setuptools if simpler). `src/` layout.
- No other runtime dependencies in the skeleton. Pydantic arrives with `mcp`; dataclasses are fine for internal models.
- Node.js is only needed on the developer machine for MCP Inspector.
 
---
 
## 4. Repository layout
 
```
aaos-adb-mcp/
  src/aaos_adb_mcp/
    __init__.py
    __main__.py          # python -m aaos_adb_mcp -> server.main()
    server.py            # FastMCP instance, tool registration, instructions text, main()
    config.py            # env vars, limits, defaults (single source of truth)
    errors.py            # AdbError hierarchy: AdbNotFound, NoDevice, MultipleDevices, Unauthorized, DeviceNotReady,
                         # AdbTimeout, AdbCommandFailed, InvalidArgument; plus ConfigError (startup only). No SDK import.
    adb.py               # AdbRunner protocol, SubprocessAdbRunner (byte cap, timeout), device resolution
    validation.py        # regexes + validators for serial, service, tag, duration, priority, buffer
    allowlist.py         # DUMPSYS_ALLOWLIST (name -> note, max_chars), LOGCAT_BUFFERS
    models.py            # Device, DeviceList, AllowedService(List), LogRecord, LogcatResult, ... (dataclasses)
    redact.py            # redaction patterns and redact_text() / redact_record()
    tools/
      __init__.py
      devices.py         # list_devices                      (implemented in skeleton)
      allowed.py         # list_allowed_dumpsys_services     (implemented in skeleton)
      logcat.py          # logcat                            (spec only, milestone M3)
      props.py           # get_props                         (spec only, milestone M4)
      dumpsys.py         # dumpsys                           (spec only, milestone M4)
    logs/
      __init__.py
      parser.py          # threadtime parsing                (M3)
      filters.py         # level/tag/time/grep, collapse     (M3)
      pipeline.py        # LogPipeline protocol + built-in implementation (M3, adapter seam)
  tests/
    conftest.py          # FakeAdbRunner fixture, fake adb executable for runner tests, --emulator option
    fixtures/
      README.md          # rules: synthetic or emulator-only, no personal/company data
      adb_devices_one.txt, adb_devices_multi.txt, adb_devices_unauthorized.txt
      logcat_synthetic_small.txt   # hand-written, labelled synthetic (M3)
    test_validation.py
    test_config.py
    test_adb_runner.py
    test_devices.py
    test_server_registration.py
    test_stdio_smoke.py
    emulator/            # tests marked @pytest.mark.emulator, skipped unless pytest --emulator
  docs/
    PROJECT_BRIEF.md     # this file
    design.md            # architecture, data flow, limits
    security-model.md    # threat model and invariants (see section 8)
    tools.md             # tool reference with parameters, limits, examples
    comparison.md        # FlashZ vs iksnerd vs this project (from section 1)
  .github/
    workflows/ci.yml
    dependabot.yml
    ISSUE_TEMPLATE/bug_report.md
  CLAUDE.md  Makefile  pyproject.toml  SECURITY.md  LICENSE (MIT)  README.md  .gitignore  .mcp.json.example
```
 
Skeleton rule: **only tools that are fully implemented and tested are registered with the server.** Files for M3/M4 tools may exist as typed stubs with docstrings and `NotImplementedError`, but must not be registered (a half-working tool visible to the model is worse than none).
 
---
 
## 5. Tool catalogue
 
All device tools take an optional `serial`. Resolution:
1. If given: validate it, then require it in `adb devices -l` with state `device` (one extra cheap adb call, in exchange for specific errors: not connected, unauthorized, offline).
2. Else, if `AAOS_ADB_MCP_SERIAL` is set: the same, with errors naming the variable.
3. Else, if exactly one device is in state `device`: use it.
4. Otherwise raise a clear error listing the options (several ready devices; only unauthorized ones; only not-ready ones; none).

Every tool returns an object (a wrapper dataclass), never a bare list, so that even an empty result yields one JSON text block for clients that ignore `structuredContent`. Tools are registered with `ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False)`.
 
### 5.1 `list_devices` (skeleton, M2)
- Runs `adb devices -l`. Parses lines after the `List of devices attached` header. Ignore daemon start messages.
- Returns `{"devices": [Device]}`: `serial`, `state` (`device`, `offline`, `unauthorized`, `no permissions`, ...), and when present `model`, `product`, `device`, `transport_id`. The `usb:` path is not returned; the long udev hint after `no permissions` is dropped. Output without the header line is an error, not an empty list.
- An empty list is a normal result, not an error.
- No parameters. Output is tiny by nature.
- Tests: one device, several devices (emulator and network serials), unauthorized device, empty list, noise lines.
 
### 5.2 `list_allowed_dumpsys_services` (skeleton, M2)
- No adb call. Returns `{"services": [{name, note, max_chars}]}` so the model knows what it may request.
- Until `dumpsys` is registered (M4), the description must say that the dumpsys tool is not available yet, and the server instructions must not name unregistered tools (a test enforces the latter).
 
### 5.3 `logcat` (M3)
Parameters:
- `serial` (optional)
- `lines`: int, default 200, range 1-2000. Number of recent lines to fetch.
- `min_priority`: one of `V D I W E F`, default `W`.
- `tags`: optional list of tags (validated, max 10).
- `buffers`: optional subset of the allowed buffers `main`, `system`, `crash`, `events` (default `main`, `system`, `crash`). `radio` is excluded because it can carry telephony identifiers. **VERIFY** which buffers the AAOS emulator exposes (`logcat -g -b all`) and whether several buffers are passed as repeated `-b` or one comma-separated `-b`.
- `grep`: optional plain substring, applied on the host (never sent to the device).
- `since`: optional duration like `90s`, `5m`, `1h`. **Semantics:** relative to the *newest record in the fetched data*, not to the device clock. threadtime output has no year and the device clock may be wrong.
- `collapse_repeats`: bool, default true.
 
Behaviour:
1. Device command, built only from validated parts: `logcat -d -v threadtime -t <lines> [-b <buffers>] [filterspecs]`. **VERIFY** whether `-t N` is applied before or after filterspecs; if before, over-fetch and trim on the host. Always re-apply level/tag filters on the host.
2. Parse into `LogRecord(line_no, time, pid, tid, level, tag, message, raw)`. `line_no` is the original line number in the fetched data. Lines not matching the header (for example stack-trace continuation lines) attach to the previous record.
3. Filter (level, tags, grep, since), then collapse consecutive identical `(level, tag, message)` records into one with a counter `(x N)`.
4. **Crash blocks are never cut in the middle.** v1 heuristics: `AndroidRuntime` with `FATAL EXCEPTION` plus its stack; `ANR in` from `ActivityManager` plus its context; native crash markers from `DEBUG`/`libc` (`Fatal signal`, `*** ***`). Keep them whole even if they would otherwise be filtered.
5. Redact (section 7).
6. Enforce the character cap. Truncation policy: drop the oldest non-crash lines first; insert an explicit marker line `[... N older lines omitted ...]`. If crash blocks alone exceed the cap, keep the newest crash blocks whole and drop older ones with the same kind of marker; if a single block exceeds the cap, keep its header lines and the top of its stack, then a marker. (Gap in revision 1: "never cut" and "hard cap" could conflict.)
 
Returns (JSON-like): `device`, `meta` (`requested_lines`, `fetched_lines`, `returned_lines`, `collapsed_groups`, `truncated`, `redacted`, `min_priority`, `since`), and `text` (lines prefixed with the original line number).
 
### 5.4 `get_props` (M4)
- Parameters: `serial`, `prefix` (optional, e.g. `ro.build`), `names` (optional list), `max_items` (default 100, max 300).
- Runs `shell getprop` with **no user input on the device command line**; filters on the host. Parse `[key]: [value]`.
- Values of sensitive keys (serial numbers, IMEI-like, MAC-like) are redacted. Keep the sensitive-key list in `redact.py`.
 
### 5.5 `dumpsys` (M4)
- Parameters: `serial`, `service` (must be in `DUMPSYS_ALLOWLIST`), `max_chars` (default 20000, capped by service entry and global hard max).
- Runs `shell dumpsys <service>` only after the exact-match allowlist check. No extra arguments from the caller in v1.
- Output passes through redaction and the character cap; truncation adds a marker and keeps the head plus a short tail. Note: if adb output exceeds `AAOS_ADB_MCP_MAX_BYTES`, the runner stops adb and only the head exists; then return the head with a marker saying the output was cut at the byte cap (no tail).
- Initial allowlist (a **proposal to review**; each entry gets a note and a cap): `car_service` (**VERIFY** name and output on the AAOS emulator), `activity`, `power`, `battery`, `display`, `meminfo`, `user`, `window`.
  Explicitly excluded because they tend to contain personal data: `account`, `wifi`, `location`, `telephony.registry`, `notification`, `clipboard`, and anything not listed.
- Extending the allowlist is a code change, not a runtime option, in v1.
 
### 5.6 Later (not in the skeleton or week 7 unless time remains)
- `doctor`: adb found, version, server running, device count, per-device state.
- Vehicle-property access (VHAL) through whatever is verified to work on the AAOS emulator. **VERIFY first**, then specify.
- `logcat_digest`: see section 6.
 
---
 
## 6. Soft relation with logcat-digest
 
logcat-digest (https://github.com/Piotr-Codevision/logcat-digest) is a sibling project by the same owner: a Python CLI that parses `threadtime` logcat, filters locally, redacts, and then asks the Claude API for a summary. Its pipeline is **not implemented yet** (only the CLI interface and README exist), and at the time of writing only its README has been reviewed. The relationship is intentionally loose, in three levels:
 
**Level 0 (the skeleton and week-7 MVP): no dependency.**
`aaos-adb-mcp` ships its own small `logs/` module (parser, filters, collapse, redaction). Use the same record model as the planned logcat-digest design: `{line_no, time, pid, tid, level, tag, message}`. This keeps the two projects convertible later. **Do not import `logcat_digest` anywhere in the skeleton.**
 
**Level 1 (optional): shared pipeline.**
Define in `logs/pipeline.py` a small protocol, for example `LogPipeline.process(raw_text, options) -> ProcessedLog`, with the built-in implementation as default. Later, an optional extra `aaos-adb-mcp[digest]` (git dependency on logcat-digest, no PyPI) may provide an alternative implementation, selected only if the package imports successfully. **Before writing that adapter, read logcat-digest's actual source and align with it. If its API is not stable, stay at Level 0.**
 
**Level 2 (optional tool): `logcat_digest`.**
Registered only if the package is importable **and** `AAOS_ADB_MCP_ENABLE_DIGEST=1`. It returns the *local* part of the digest: a condensed, severity-ranked incident list with line numbers. **It never calls the Claude API.** Reasons: the host model (Claude Code) already does the summarising; calling the API from inside the server would bill twice and send logs over a second channel.
 
Summary: shared ideas and record model now; shared code later and only if it is cheap; no LLM call inside the MCP server.
 
---
 
## 7. Redaction (applies to logcat, getprop, dumpsys)
 
Best effort; say so in the README. Patterns (initial): e-mail addresses, IPv4/IPv6 addresses, MAC addresses, device serial numbers (also from `ro.serialno`-style props), bearer or API-token-looking strings, long hex or base64 secrets, `password=`/`token=`/`key=` style assignments. Replace with typed placeholders (`<email>`, `<ip>`, `<mac>`, `<serial>`, `<secret>`). Unit-test each pattern, including false-positive checks on ordinary log lines (timestamps and versions must not be eaten).
Opt-out for the human only: `AAOS_ADB_MCP_ALLOW_UNREDACTED=1`. No tool parameter exposes it.
 
---
 
## 8. Security model (to be expanded in docs/security-model.md and SECURITY.md)
 
Assets: the connected device, the developer's machine, and data inside logs. Threats: command injection through arguments that reach the device shell; model-driven destructive actions; leakage of personal or company data; context flooding.
Controls: read-only tool set; exact-match allowlists; strict regexes; list-form subprocess; no generic shell; byte and character caps; timeouts; default redaction; stderr-only logging; tests that attempt injection.
 
Validation rules (put in `validation.py`, test all of them). All regexes are ASCII-only (`re.ASCII`, `[0-9]` instead of `\d`) and applied with `fullmatch`, so a trailing newline never passes (`re.match(r"^...$")` would let `"x\n"` through). Non-`str` values are rejected; for integers, `bool` is rejected. The runner validates `serial` again right before building the command and rejects NUL bytes in any argument.
- `serial`: `^[A-Za-z0-9._:\-]{1,64}$` (covers `emulator-5554` and `host:port`).
- `tag`: `^[A-Za-z0-9_.\-]{1,64}$`, at most 10 tags.
- `service`: exact membership in `DUMPSYS_ALLOWLIST`.
- `priority`: exact member of `V D I W E F`.
- `buffer`: exact member of `LOGCAT_BUFFERS`.
- `since`: `[0-9]{1,4}[smh]` (full match).
- Reject anything else with `InvalidArgument` and a message naming the field. Include tests such as `service="car_service; id"`, `serial="emulator-5554 && x"`, `tag="a b"`, newline characters in any field.
 
---
 
## 9. Configuration (all optional; defined only in config.py)
 
| Variable | Default | Meaning |
|---|---|---|
| `ADB_PATH` | autodetect (`ANDROID_HOME`, `ANDROID_SDK_ROOT`, PATH) | adb binary |
| `AAOS_ADB_MCP_SERIAL` | unset | default device serial |
| `AAOS_ADB_MCP_TIMEOUT_S` | 15 (max 60) | per adb call timeout |
| `AAOS_ADB_MCP_MAX_CHARS` | 30000 (hard max 100000) | returned text cap |
| `AAOS_ADB_MCP_MAX_BYTES` | 2000000 (hard max 20000000) | bytes of stdout read from adb; on overflow adb is stopped and the result is marked `truncated` |
| `AAOS_ADB_MCP_ALLOW_UNREDACTED` | off | human-only redaction opt-out |
| `AAOS_ADB_MCP_ENABLE_DIGEST` | off | enables the optional `logcat_digest` tool |

Parsing rules: a value that cannot be parsed or is below its minimum (timeout 1 s, max chars 1000, max bytes 10000) stops the server at startup with a message on stderr (exit code 2). A value above its hard maximum is clamped, with a warning on stderr. Flags accept `1/true/yes/on` and `0/false/no/off`. adb is located lazily on the first call, so the server starts without adb and reports "adb not found" through the tool. Setting `AAOS_ADB_MCP_ALLOW_UNREDACTED` logs a warning at startup.
 
---
 
## 10. MCP server details
 
- Server name: `aaos-adb`. Provide `instructions` text on initialization (read-only; output is bounded and redacted; call `list_devices` first; call `list_allowed_dumpsys_services` before `dumpsys`; prefer small `lines`, raise `min_priority` before raising `lines`).
- Tool descriptions are prompts: precise, short, with parameter semantics and limits. Mark tools read-only via annotations if the SDK supports it.
- Tool errors: tool code raises `AdbError` subclasses from `errors.py`; a wrapper in `server.py` converts them to the SDK's `ToolError`, which the SDK returns as an error result (`isError: true`, text `Error executing tool <name>: <message>`). Any other exception reaches the model only as "Error executing tool <name>". No stack traces.
- Transport: stdio only.
- Client config example (`.mcp.json.example`):
  ```json
  { "mcpServers": { "aaos-adb": { "command": "python", "args": ["-m", "aaos_adb_mcp"] } } }
  ```
  Also document `claude mcp add` usage in the README. **VERIFIED** against `claude mcp add --help` (Claude Code 2.1.346): `claude mcp add [--scope local|user|project] [-e KEY=value] <name> -- <command> [args...]`. Use the absolute path of the venv's python.
 
---
 
## 11. Testing and CI
 
- `FakeAdbRunner` returns canned output from `tests/fixtures`; every tool is tested through it. No test may require a device or network.
- Required tests for the skeleton: all validators (accept and reject cases, injection attempts); runner behaviour (timeout, byte cap, adb not found, nonzero exit); device resolution (none, one, several, unauthorized); `list_devices` parsing; server registration (the registered tool set equals exactly the implemented one, all names unique, descriptions non-empty); stdio smoke test if the SDK makes it cheap (start the server, list tools).
- Tests that need a real emulator: `tests/emulator/`, marked `@pytest.mark.emulator`, skipped by default, run with `make test-emulator`.
- CI (`ci.yml`): checkout, set up Python 3.11 and 3.12, install `.[dev]`, `ruff check`, `ruff format --check`, `pytest`. No secrets, no network beyond package installation. `dependabot.yml`: pip and github-actions, weekly.
 
### Makefile targets
`venv`, `install`, `check` (ruff check + ruff format --check + pytest), `format`, `test`, `test-emulator`, `inspect` (MCP Inspector UI: `npx -y @modelcontextprotocol/inspector <venv python> -m aaos_adb_mcp`; **VERIFY** the browser UI), `inspect-cli` (headless: add `--cli ... --method tools/list`; **VERIFIED** with Inspector 2.18.0), `run`.

Lint: ruff with `T20` (bans `print()`, enforcing rule 6) and `S` (bandit) among the selected rule sets.
 
---
 
## 12. Documentation to produce
 
- **README.md** in this order: one-sentence description and differentiation; example session in Claude Code (3-4 exchanges; mark clearly any example that is illustrative rather than captured); install and client configuration; tool list with limits; security model summary; limitations (best-effort redaction, AAOS coverage verified only on the emulator versions listed, `threadtime` only); comparison with other adb MCP servers; link to logcat-digest.
- **SECURITY.md**: supported scope, how to report a vulnerability privately, the security invariants.
- **CLAUDE.md** (for future Claude Code sessions in this repo): the hard rules from section 2, the commands (`make check`, `make inspect`), the milestone list, "never add write tools", "never commit real logs", "ask before extending the allowlist".
- **docs/**: design, security-model, tools, comparison as listed in section 4.
 
---
 
## 13. Milestones and acceptance criteria
 
| # | Scope | Acceptance |
|---|---|---|
| M0 | Repo scaffolding: layout, pyproject, Makefile, ruff, pytest, CI, dependabot, LICENSE, README stub, SECURITY.md, CLAUDE.md, .gitignore | `make check` passes on a clean checkout; CI config is valid. **Done 14 Dec** (CI not yet run on GitHub) |
| M1 | `config.py`, `errors.py`, `validation.py`, `allowlist.py`, `adb.py` (runner with timeout and byte cap, device resolution), `FakeAdbRunner` | All validator and runner tests pass, including injection attempts. **Done 14 Dec** |
| M2 | `server.py`, `__main__.py`, tools `list_devices` and `list_allowed_dumpsys_services`, instructions text | Server starts on stdio; MCP Inspector lists exactly two tools; `list_devices` works through the fake runner and (manually) against a real adb. **Done 14 Dec** (real adb with no device attached; repeat with the emulator) |
| M3 | `logs/` module and `logcat` tool | Parser, filter, collapse, crash-block and redaction tests pass on synthetic fixtures; output caps enforced |
| M4 | `get_props` and `dumpsys` with allowlist | Injection tests pass; unknown services rejected; caps enforced; `car_service` behaviour **VERIFIED** on an AAOS emulator |
| M5 | Documentation complete; manual scenario on an AAOS emulator through Claude Code | README contains a real captured example session |
| M6 (optional) | Level 1/2 integration with logcat-digest | Only if its pipeline exists and its API is stable |
 
The **skeleton task** for the Claude Code session is **M0 + M1 + M2**. Mapping to the learning plan: Monday 14 Dec = M0-M2 (and the AAOS emulator image downloading in the background), Tuesday = M3, Wednesday = M4 plus Claude Code integration test, Thursday = M5.
 
---
 
## 14. Things the Claude Code session must not do
 
- Create or push to a GitHub remote, publish to PyPI, or change repository settings (the owner does this).
- Add write tools, a generic shell tool, UI automation, or any network call.
- Add or commit real logs, device serials of real hardware, tokens, or company data.
- Guess AAOS commands: mark them **VERIFY** and leave them for the emulator session.
- Register unfinished tools.
 
Questions to ask the owner if unclear: final repository name (proposed `aaos-adb-mcp`) and which AAOS emulator image and API level will be used. (Copyright holder: answered by the existing LICENSE.)
 
---
