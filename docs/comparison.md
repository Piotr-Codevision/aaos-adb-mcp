# Comparison with other adb MCP servers

Based on a review of the projects' READMEs on 14 Dec 2026 (PROJECT_BRIEF.md
section 1). Their feature sets change. Check the projects themselves before relying
on this table.

| | FlashZ/adb-mcp | iksnerd/adb-mcp | aaos-adb-mcp |
|---|---|---|---|
| Language / transport | Python, stdio | not reviewed | Python, stdio |
| Tool count | about 90 | roughly 73-81 (their docs disagree) | 2 now, 5 planned |
| Focus | general Android | mobile app development (Gradle, UI automation, biometrics, emulator controls) | AAOS inspection |
| Write tools | many (root, remount, set_prop, install, delete_file, ...) | yes (UI automation, emulator controls) | none, by construction |
| Generic shell | `run_shell`, opt-in via `ADB_MCP_ALLOW_SHELL=1` | no | no |
| AAOS knowledge | not in README | no | allowlisted car/AAOS services and properties (to be verified on the emulator) |
| Logcat limits | undocumented | `since`, `priority`, `tags`, default tail of 500 lines for streaming | lines 1-2000, priority/tag/time filters, collapse, crash blocks kept whole, character cap (M3) |
| Redaction | not documented | opt-in `redact` | on by default; only the human can turn it off |
| License | MIT | not reviewed | MIT |

## When to use which

- You need to install apps, drive the UI, or run arbitrary shell commands: use a
  general server such as FlashZ/adb-mcp or iksnerd/adb-mcp.
- You want a model to diagnose an AAOS emulator or device without being able to change
  it, and with output small enough for the context window: use this one.
