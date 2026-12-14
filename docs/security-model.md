# Security model

## Assets

- The connected device or emulator, and its state.
- The developer's machine (which runs adb and this server).
- Data inside logs, properties and dumpsys output: personal data, identifiers,
  tokens, company data.
- The model's context window (an availability asset: flooding it degrades the session).

## Threats

| Threat | Example |
|---|---|
| Command injection through arguments that reach the device shell | `service="car_service; reboot"`, `serial="emulator-5554 && x"`, a newline in a tag |
| Model-driven destructive actions | the model "helpfully" setting a property or uninstalling an app |
| Data leakage | e-mail addresses, IPs, MACs, serials or tokens in logcat reaching the model |
| Context flooding | a huge dumpsys or a full logcat buffer returned verbatim |
| Hanging calls | adb waiting for a device forever |

## Controls

| Control | Where | Status |
|---|---|---|
| No write tools, no generic shell | `server.py` registers read-only tools only | M2 |
| Registered set equals the implemented set | `tests/test_server_registration.py` | M2 |
| List-form subprocess, `shell=False`, stdin closed | `adb.py` | M1 |
| Strict ASCII regexes with `fullmatch`; exact-match allowlists | `validation.py`, `allowlist.py` | M1 |
| Serial re-validated in the runner; NUL bytes rejected | `adb.py` | M1 |
| Injection tests for every validator | `tests/test_validation.py`, `tests/test_adb_runner.py` | M1 |
| Timeout on every adb call | `adb.py`, `config.py` | M1 |
| Byte cap while reading adb stdout | `adb.py` | M1 |
| Character cap on returned text | M3/M4 tools | planned |
| Default redaction, not switchable by the model | `redact.py` | planned (M3) |
| Logging to stderr only; `print()` banned by lint | `server.py`, ruff `T20` | M0 |
| Error messages do not echo rejected values | `validation.py` | M1 |
| Unexpected exceptions do not leak details to the model | SDK + test | M2 |

## Invariants (must hold for every change)

1. No tool changes device state.
2. Nothing reaches a device command line without passing `validation.py`.
3. Every adb call has a timeout and a byte cap.
4. Redaction cannot be disabled by a tool parameter.
5. stdout carries only MCP protocol messages.

## Residual risks

- Redaction is pattern-based and best effort.
- Device serials are shown to the model by design: it needs them to pick a device.
  The serial of a real device identifies hardware. Prefer emulators for demos.
- adb errors are shortened to the first line (200 characters, printable only) but
  are otherwise passed through.
- The allowlisted dumpsys services are a proposal. Their output on AAOS still has to
  be reviewed for personal data (**VERIFY** in M4).
