# Test fixtures

Rules (see PROJECT_BRIEF.md section 2, rule 9):

- Every fixture is **synthetic** (hand-written) or captured from an **emulator only**.
- No real or company logs, no serial numbers of real hardware, no personal data,
  no tokens. IP addresses use documentation ranges (192.0.2.0/24, 2001:db8::/32).
- Record each fixture and its kind in the table below.

| File | Kind | Notes |
|---|---|---|
| `adb_devices_one.txt` | synthetic | one emulator, plus adb daemon start-up noise before the header |
| `adb_devices_multi.txt` | synthetic | two emulators and one network (host:port) device |
| `adb_devices_unauthorized.txt` | synthetic | one unauthorized device (made-up serial) and one offline emulator |

Device product/model names here are made up (`synthetic_car_*`); they are not
the real AAOS emulator values. Replace them with emulator captures in M5.
