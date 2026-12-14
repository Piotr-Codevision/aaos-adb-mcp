# Tool reference

All tools are read-only (`readOnlyHint: true`, `idempotentHint: true`,
`openWorldHint: false`) and return structured output: a JSON object that is also
sent as one text block. Errors come back as tool errors with a short message, for
example `Error executing tool list_devices: timed out after 15 s`.

## Available

### `list_devices`

Lists devices and emulators visible to adb (`adb devices -l`).

- Parameters: none.
- Returns: `{"devices": [{"serial", "state", "model", "product", "device", "transport_id"}]}`.
  `model`, `product`, `device` and `transport_id` are `null` when adb does not report them.
  `state` is adb's state: `device` (ready), `offline`, `unauthorized`, `no permissions`, ...
  The `usb:` path is not returned.
- Limits: one adb call, with the configured timeout and byte cap.
- Errors: `adb not found: ...`, `timed out after N s`, `adb failed (exit N): ...`.
  An empty device list is a normal result, not an error.

Example result (synthetic):

```json
{"devices": [{"serial": "emulator-5554", "state": "device", "model": "Synthetic_Car",
              "product": "synthetic_car_x86_64", "device": "synthetic_car64", "transport_id": "1"}]}
```

### `list_allowed_dumpsys_services`

Lists the dumpsys services the server allows (no adb call).

- Parameters: none.
- Returns: `{"services": [{"name", "note", "max_chars"}]}`.
- The `dumpsys` tool itself is not available yet (M4).

## Planned (not registered)

Device tools take an optional `serial`. If it is omitted and exactly one device is
ready, that device is used. Otherwise the error lists the options.

### `logcat` (M3)

`serial`, `lines` (200, 1-2000), `min_priority` (`V D I W E F`, default `W`), `tags` (at most 10),
`buffers` (subset of `main system crash events`; default `main system crash`; **VERIFY** on the
AAOS emulator), `grep` (host-side substring), `since` (`90s`/`5m`/`1h`, relative to the newest
fetched record), `collapse_repeats` (default true). Crash blocks are kept whole. Output is
redacted and capped.

### `get_props` (M4)

`serial`, `prefix`, `names`, `max_items` (100, max 300). Runs `getprop` with no user input on
the device command line and filters on the host. Sensitive values are redacted.

### `dumpsys` (M4)

`serial`, `service` (exact allowlist member), `max_chars` (20,000, capped per service).
No extra arguments in v1. Output is redacted and capped (head plus a short tail).
