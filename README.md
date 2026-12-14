# aaos-adb-mcp

Read-only MCP server for inspecting Android Automotive (AAOS) devices and emulators over adb, with redacted, size-limited output.

Unlike general-purpose adb MCP servers, it knows which services matter on automotive
builds. It has no write tools and no generic shell. Every tool has hard output limits,
and redaction is on by default.

> **Status: early skeleton (milestones M0-M2).** Two tools work today: `list_devices`
> and `list_allowed_dumpsys_services`. `logcat`, `get_props` and `dumpsys` come in
> M3/M4. See [docs/PROJECT_BRIEF.md](docs/PROJECT_BRIEF.md).

## Example session

*Illustrative only, not a captured session. A real captured session will replace it in M5.*

> **You:** Which devices can you see?
>
> **Claude Code** calls `list_devices` and replies: one AAOS emulator, `emulator-5554`, state `device`.
>
> **You:** What can you dump from it?
>
> **Claude Code** calls `list_allowed_dumpsys_services` and lists the allowed
> services (`car_service`, `activity`, `power`, ...) with their output caps.

## Install

Requires Python >= 3.11 and Android platform-tools (`adb`).

```sh
git clone <this repository>
cd aaos-adb-mcp
make install          # creates .venv and installs the package with dev tools
make check            # lint + tests, no device needed
```

## Client configuration

### Claude Code

```sh
claude mcp add aaos-adb -- /absolute/path/to/aaos-adb-mcp/.venv/bin/python -m aaos_adb_mcp
# with options, and shared with the project through .mcp.json:
claude mcp add --scope project aaos-adb -e AAOS_ADB_MCP_SERIAL=emulator-5554 \
  -- /absolute/path/to/aaos-adb-mcp/.venv/bin/python -m aaos_adb_mcp
```

The syntax was checked against `claude mcp add --help` in Claude Code 2.1.346.

### Any MCP client (`.mcp.json`)

See [.mcp.json.example](.mcp.json.example). `python` must be the interpreter where
the package is installed. Use the absolute path to `.venv/bin/python` if unsure.

### Configuration

All settings are optional environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `ADB_PATH` | autodetect (`ANDROID_HOME`, `ANDROID_SDK_ROOT`, `PATH`) | adb binary |
| `AAOS_ADB_MCP_SERIAL` | unset | default device serial |
| `AAOS_ADB_MCP_TIMEOUT_S` | 15 (max 60) | timeout per adb call |
| `AAOS_ADB_MCP_MAX_CHARS` | 30000 (hard max 100000) | cap on returned text |
| `AAOS_ADB_MCP_MAX_BYTES` | 2000000 | bytes read from adb before stopping it |
| `AAOS_ADB_MCP_ALLOW_UNREDACTED` | off | redaction opt-out, for the human only |
| `AAOS_ADB_MCP_ENABLE_DIGEST` | off | reserved for the optional `logcat_digest` tool |

## Tools

| Tool | Status | Limits |
|---|---|---|
| `list_devices` | available | one `adb devices -l` call; timeout and byte cap |
| `list_allowed_dumpsys_services` | available | no adb call |
| `logcat` | M3 | 1-2000 lines, priority/tag/time filters, redacted, character cap |
| `get_props` | M4 | no user input on the device command line, at most 300 items |
| `dumpsys` | M4 | allowlisted services only, per-service character cap |

Details: [docs/tools.md](docs/tools.md).

## Security model

- Read-only by construction: no write tools, no generic shell, exact-match allowlists.
- adb runs from an argument list (no shell on the host). Every value that reaches
  the device shell passes a strict validator.
- Every call has a timeout, a byte cap and a character cap.
- Redaction is on by default and only the human can turn it off.
- Logs go to stderr. stdout carries only MCP messages.

Details: [SECURITY.md](SECURITY.md) and [docs/security-model.md](docs/security-model.md).

## Limitations

- Redaction (from M3) is **best effort**: patterns can miss data or match too much.
- AAOS coverage will be verified only on the emulator versions listed here (none yet).
- logcat parsing supports the `threadtime` format only.
- stdio transport only.

## Comparison with other adb MCP servers

See [docs/comparison.md](docs/comparison.md). In short: FlashZ/adb-mcp and
iksnerd/adb-mcp cover general Android development with many tools, including write
tools. This server does less on purpose: it is read-only, AAOS-focused and frugal
with context.

## Related

[logcat-digest](https://github.com/Piotr-Codevision/logcat-digest): a sibling CLI that
parses, filters and redacts logcat before summarising it. This server shares its log
record model, not its code. See the brief, section 6.

## License

MIT. See [LICENSE](LICENSE).
