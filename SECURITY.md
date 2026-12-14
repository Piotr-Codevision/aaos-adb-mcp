# Security policy

## Scope

aaos-adb-mcp is a local, read-only MCP server that runs `adb` on the developer's
machine against AAOS emulators and devices the developer connects. In scope:

- command injection through tool arguments that reach the host or the device shell;
- any way to change device state through the server's tools;
- leakage of personal or company data through tool output (redaction bypass,
  missing output caps);
- context flooding (unbounded output or missing timeouts).

Out of scope: vulnerabilities in adb itself, in the MCP client, or in the
Android build on the device.

Supported versions: the latest commit on `main`. There are no releases yet.

## Reporting a vulnerability

Please report privately through GitHub's **"Report a vulnerability"** button on the
repository's Security tab (private vulnerability reporting). Do not open a public
issue. Do not include real device logs or serial numbers in the report: describe the
input and the observed output with synthetic values.

<!-- VERIFY: the owner must enable private vulnerability reporting in the repository
settings once the GitHub repository exists. -->

## Security invariants

1. **Read-only.** No tool changes device state. There is no write tool and no generic shell.
2. **No shell on the host.** adb is started with an argument list, never `shell=True`.
3. **Validated device arguments.** Every value that reaches a device command line passes
   a strict regex or exact-match allowlist (`src/aaos_adb_mcp/validation.py`). Values are
   checked as ASCII with full-string matching, so trailing newlines and Unicode
   look-alikes are rejected.
4. **Allowlists are code.** dumpsys services and logcat buffers can only be extended
   by a reviewed code change.
5. **Bounded output.** Each adb call has a timeout and a byte cap on stdout. Returned
   text has a character cap.
6. **Redaction on by default** (from milestone M3). It is best effort, and no tool
   parameter can disable it.
7. **stdout carries only MCP protocol messages.** All logging goes to stderr.
8. **No network calls** other than adb's own connections, and no LLM API calls.

See `docs/security-model.md` for the threat model.
