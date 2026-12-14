"""Tool: list_devices."""

from __future__ import annotations

from .. import adb
from ..adb import AdbRunner
from ..models import DeviceList

NAME = "list_devices"
TITLE = "List adb devices"
DESCRIPTION = " ".join(
    (
        "List devices and emulators visible to adb (`adb devices -l`). Read-only; call this first.",
        "Returns {devices: [...]}; each entry has serial and state, plus model, product, device",
        "and transport_id when adb reports them.",
        "Only devices in state 'device' can be inspected; 'unauthorized' means the USB debugging",
        "prompt must be accepted on the device.",
        "Other tools take an optional serial: it is required when more than one device is ready.",
        "No parameters.",
    )
)


def list_devices(runner: AdbRunner) -> DeviceList:
    return DeviceList(devices=adb.list_devices(runner))
