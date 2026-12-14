"""`adb devices -l` parsing, device resolution and the list_devices tool function."""

from __future__ import annotations

import pytest

from aaos_adb_mcp.adb import parse_devices, resolve_serial
from aaos_adb_mcp.errors import (
    AdbCommandFailed,
    AdbTimeout,
    DeviceNotReady,
    InvalidArgument,
    MultipleDevices,
    NoDevice,
    Unauthorized,
)
from aaos_adb_mcp.models import Device, DeviceList
from aaos_adb_mcp.tools.devices import list_devices
from tests.conftest import FakeAdbRunner, load_fixture

HEADER = "List of devices attached\n"


# --- parsing -----------------------------------------------------------------


def test_parse_one_device_ignores_daemon_noise() -> None:
    assert parse_devices(load_fixture("adb_devices_one.txt")) == [
        Device(
            serial="emulator-5554",
            state="device",
            model="Synthetic_Car",
            product="synthetic_car_x86_64",
            device="synthetic_car64",
            transport_id="1",
        )
    ]


def test_parse_multi_with_network_serial() -> None:
    devices = parse_devices(load_fixture("adb_devices_multi.txt"))
    assert [d.serial for d in devices] == ["emulator-5554", "emulator-5556", "192.0.2.10:5555"]
    assert {d.state for d in devices} == {"device"}
    assert devices[2].model == "Synthetic_Car_2"
    assert devices[2].transport_id == "3"


def test_parse_unauthorized_and_offline() -> None:
    devices = parse_devices(load_fixture("adb_devices_unauthorized.txt"))
    assert devices == [
        Device("SYNTHETIC0001", "unauthorized", transport_id="4"),
        Device("emulator-5554", "offline", transport_id="5"),
    ]


@pytest.mark.parametrize(
    "text", ["", HEADER, HEADER + "\n\n", "* daemon started successfully\n" + HEADER]
)
def test_parse_empty(text: str) -> None:
    assert parse_devices(text) == []


def test_parse_noise_after_header_and_tab_format() -> None:
    text = HEADER + "* daemon started successfully\n\nemulator-5554\tdevice\n   \n"
    assert parse_devices(text) == [Device("emulator-5554", "device")]


def test_parse_no_permissions_drops_hint() -> None:
    text = HEADER + (
        "SYNTHETIC0002   no permissions (user in plugdev group; are your udev rules wrong?); "
        "see [http://developer.android.com/tools/device.html] usb:1-2 transport_id:7\n"
    )
    assert parse_devices(text) == [Device("SYNTHETIC0002", "no permissions", transport_id="7")]


def test_parse_usb_field_not_exposed() -> None:
    (d,) = parse_devices(HEADER + "SYNTHETIC0003 device usb:3-1 product:p model:m device:d\n")
    assert d == Device("SYNTHETIC0003", "device", model="m", product="p", device="d")


def test_parse_without_header_is_an_error() -> None:
    with pytest.raises(AdbCommandFailed, match="unexpected output"):
        parse_devices("something unexpected\n")


# --- resolution ----------------------------------------------------------------


def test_resolve_single_ready_device(fake_adb: FakeAdbRunner) -> None:
    fake_adb.devices("adb_devices_one.txt")
    assert resolve_serial(fake_adb) == "emulator-5554"


def test_resolve_none(fake_adb: FakeAdbRunner) -> None:
    fake_adb.add(["devices", "-l"], HEADER)
    with pytest.raises(NoDevice, match=r"^no devices"):
        resolve_serial(fake_adb)


def test_resolve_multiple_lists_serials(fake_adb: FakeAdbRunner) -> None:
    fake_adb.devices("adb_devices_multi.txt")
    with pytest.raises(MultipleDevices) as exc:
        resolve_serial(fake_adb)
    assert str(exc.value) == (
        "multiple devices: pass serial (emulator-5554, emulator-5556, 192.0.2.10:5555)"
    )


def test_resolve_only_unauthorized(fake_adb: FakeAdbRunner) -> None:
    fake_adb.devices("adb_devices_unauthorized.txt")
    with pytest.raises(Unauthorized, match=r"^device unauthorized \(SYNTHETIC0001\)"):
        resolve_serial(fake_adb)


def test_resolve_only_offline(fake_adb: FakeAdbRunner) -> None:
    fake_adb.add(["devices", "-l"], HEADER + "emulator-5554 offline\n")
    with pytest.raises(DeviceNotReady, match=r"^no ready devices: emulator-5554 is offline$"):
        resolve_serial(fake_adb)


def test_resolve_ignores_not_ready_when_one_is_ready(fake_adb: FakeAdbRunner) -> None:
    fake_adb.add(["devices", "-l"], HEADER + "emulator-5554 offline\nemulator-5556 device\n")
    assert resolve_serial(fake_adb) == "emulator-5556"


def test_resolve_explicit_serial(fake_adb: FakeAdbRunner) -> None:
    fake_adb.devices("adb_devices_multi.txt")
    assert resolve_serial(fake_adb, "192.0.2.10:5555") == "192.0.2.10:5555"


def test_resolve_explicit_serial_not_connected(fake_adb: FakeAdbRunner) -> None:
    fake_adb.devices("adb_devices_one.txt")
    with pytest.raises(
        NoDevice, match=r"^device emulator-5560 not found; connected: emulator-5554$"
    ):
        resolve_serial(fake_adb, "emulator-5560")


def test_resolve_explicit_serial_unauthorized(fake_adb: FakeAdbRunner) -> None:
    fake_adb.devices("adb_devices_unauthorized.txt")
    with pytest.raises(Unauthorized):
        resolve_serial(fake_adb, "SYNTHETIC0001")


def test_resolve_explicit_serial_offline(fake_adb: FakeAdbRunner) -> None:
    fake_adb.devices("adb_devices_unauthorized.txt")
    with pytest.raises(DeviceNotReady, match=r"^device emulator-5554 is offline$"):
        resolve_serial(fake_adb, "emulator-5554")


def test_resolve_invalid_serial_makes_no_adb_call(fake_adb: FakeAdbRunner) -> None:
    with pytest.raises(InvalidArgument, match=r"^invalid serial"):
        resolve_serial(fake_adb, "emulator-5554; reboot")
    assert fake_adb.calls == []


def test_resolve_default_serial_from_config(fake_adb: FakeAdbRunner) -> None:
    fake_adb.devices("adb_devices_multi.txt")
    assert resolve_serial(fake_adb, None, "emulator-5556") == "emulator-5556"


def test_resolve_explicit_serial_beats_default(fake_adb: FakeAdbRunner) -> None:
    fake_adb.devices("adb_devices_multi.txt")
    assert resolve_serial(fake_adb, "emulator-5554", "emulator-5556") == "emulator-5554"


def test_resolve_invalid_default_serial_names_env_var(fake_adb: FakeAdbRunner) -> None:
    with pytest.raises(InvalidArgument, match=r"^invalid AAOS_ADB_MCP_SERIAL"):
        resolve_serial(fake_adb, None, "bad serial")


# --- tool function -------------------------------------------------------------


def test_list_devices_tool(fake_adb: FakeAdbRunner) -> None:
    fake_adb.devices("adb_devices_multi.txt")
    result = list_devices(fake_adb)
    assert isinstance(result, DeviceList)
    assert len(result.devices) == 3
    assert fake_adb.calls == [(None, ("devices", "-l"))]


def test_list_devices_empty_is_not_an_error(fake_adb: FakeAdbRunner) -> None:
    fake_adb.add(["devices", "-l"], HEADER)
    assert list_devices(fake_adb) == DeviceList(devices=[])


def test_list_devices_propagates_runner_errors(fake_adb: FakeAdbRunner) -> None:
    fake_adb.add(["devices", "-l"], raises=AdbTimeout(15))
    with pytest.raises(AdbTimeout, match=r"^timed out after 15 s$"):
        list_devices(fake_adb)
