"""Validators: accept and reject cases, including injection attempts."""

from __future__ import annotations

import pytest

from aaos_adb_mcp import config
from aaos_adb_mcp.allowlist import DUMPSYS_ALLOWLIST
from aaos_adb_mcp.errors import InvalidArgument
from aaos_adb_mcp.validation import (
    since_to_seconds,
    validate_buffer,
    validate_buffers,
    validate_int_range,
    validate_priority,
    validate_serial,
    validate_service,
    validate_since,
    validate_tag,
    validate_tags,
)

ARABIC_5 = "\N{ARABIC-INDIC DIGIT FIVE}"

# Strings that must never reach a device shell, whatever the field.
INJECTIONS = [
    "a; id",
    "a && id",
    "a || id",
    "a | id",
    "$(id)",
    "`id`",
    "a > /data/x",
    "a < /x",
    "a\nid",
    "a\rid",
    "a\n",
    "\na",
    "a\x00b",
    "a b",
    "a\tb",
    "'a'",
    '"a"',
    "a*",
    "a?",
    "~",
    "a#b",
    "a\\b",
    "a/b",
    "a=b",
    "",
]


# --- serial ------------------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    ["emulator-5554", "192.0.2.10:5555", "localhost:5555", "ABC123", "a.b_c-d:1", "x" * 64],
)
def test_serial_accepts(value: str) -> None:
    assert validate_serial(value) == value


@pytest.mark.parametrize(
    "value",
    [*INJECTIONS, "emulator-5554 && x", "x" * 65, "[::1]:5555"],
)
def test_serial_rejects(value: str) -> None:
    with pytest.raises(InvalidArgument, match=r"^invalid serial: "):
        validate_serial(value)


def test_serial_error_names_custom_field() -> None:
    with pytest.raises(InvalidArgument, match=r"^invalid AAOS_ADB_MCP_SERIAL: "):
        validate_serial("bad serial", "AAOS_ADB_MCP_SERIAL")


def test_error_does_not_echo_value() -> None:
    with pytest.raises(InvalidArgument) as exc:
        validate_serial("emulator-5554; reboot")
    assert "reboot" not in str(exc.value)


# --- tag / tags --------------------------------------------------------------


@pytest.mark.parametrize(
    "value", ["ActivityManager", "AndroidRuntime", "Car.Service", "a_b-c", "t" * 64]
)
def test_tag_accepts(value: str) -> None:
    assert validate_tag(value) == value


@pytest.mark.parametrize("value", [*INJECTIONS, "a:b", "t" * 65, "Tag:V"])
def test_tag_rejects(value: str) -> None:
    with pytest.raises(InvalidArgument, match=r"^invalid tag: "):
        validate_tag(value)


def test_tags_accepts_up_to_max() -> None:
    tags = [f"T{i}" for i in range(config.LOGCAT_MAX_TAGS)]
    assert validate_tags(tags) == tags


def test_tags_rejects_too_many() -> None:
    with pytest.raises(InvalidArgument, match=r"^invalid tags: at most 10"):
        validate_tags([f"T{i}" for i in range(config.LOGCAT_MAX_TAGS + 1)])


def test_tags_rejects_bare_string() -> None:
    with pytest.raises(InvalidArgument, match="must be a list"):
        validate_tags("ActivityManager")


def test_tags_rejects_bad_member() -> None:
    with pytest.raises(InvalidArgument, match=r"^invalid tags: "):
        validate_tags(["Good", "bad tag"])


# --- service -----------------------------------------------------------------


@pytest.mark.parametrize("value", sorted(DUMPSYS_ALLOWLIST))
def test_service_accepts_allowlist(value: str) -> None:
    assert validate_service(value) == value


@pytest.mark.parametrize(
    "value",
    [
        "car_service; id",
        "car_service && id",
        "car_service\n",
        " car_service",
        "car_service ",
        "CAR_SERVICE",
        "activity -a",
        "account",
        "wifi",
        "location",
        "telephony.registry",
        "notification",
        "clipboard",
        "package",
        "",
    ],
)
def test_service_rejects(value: str) -> None:
    with pytest.raises(InvalidArgument, match=r"^invalid service: not in the allowlist"):
        validate_service(value)


def test_excluded_services_are_not_in_allowlist() -> None:
    excluded = {"account", "wifi", "location", "telephony.registry", "notification", "clipboard"}
    assert excluded.isdisjoint(DUMPSYS_ALLOWLIST)


# --- priority / buffer -------------------------------------------------------


@pytest.mark.parametrize("value", ["V", "D", "I", "W", "E", "F"])
def test_priority_accepts(value: str) -> None:
    assert validate_priority(value) == value


@pytest.mark.parametrize("value", ["v", "S", "W ", "WE", "", "W\n", "E;id", "*:W"])
def test_priority_rejects(value: str) -> None:
    with pytest.raises(InvalidArgument, match=r"^invalid min_priority: "):
        validate_priority(value)


@pytest.mark.parametrize("value", ["main", "system", "crash", "events"])
def test_buffer_accepts(value: str) -> None:
    assert validate_buffer(value) == value


@pytest.mark.parametrize("value", ["radio", "all", "default", "Main", "main\n", "main,system", ""])
def test_buffer_rejects(value: str) -> None:
    with pytest.raises(InvalidArgument, match=r"^invalid buffer: "):
        validate_buffer(value)


def test_buffers_dedupes_and_keeps_order() -> None:
    assert validate_buffers(["system", "main", "system"]) == ["system", "main"]


@pytest.mark.parametrize("value", [[], "main", None, ["main", "radio"]])
def test_buffers_rejects(value: object) -> None:
    with pytest.raises(InvalidArgument, match=r"^invalid buffers: "):
        validate_buffers(value)


# --- since -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "seconds"),
    [("90s", 90), ("5m", 300), ("1h", 3600), ("0s", 0), ("9999h", 9999 * 3600)],
)
def test_since_accepts(value: str, seconds: int) -> None:
    assert validate_since(value) == value
    assert since_to_seconds(value) == seconds


@pytest.mark.parametrize(
    "value",
    [
        "",
        "90",
        "s",
        "10000s",
        "5d",
        "1.5h",
        "-5m",
        "5M",
        " 5m",
        "5m ",
        "5m\n",
        "5ms",
        ARABIC_5 + "m",
    ],
)
def test_since_rejects(value: str) -> None:
    with pytest.raises(InvalidArgument, match=r"^invalid since: "):
        validate_since(value)


# --- type checks and int ranges ----------------------------------------------


@pytest.mark.parametrize(
    "validator",
    [
        validate_serial,
        validate_tag,
        validate_service,
        validate_priority,
        validate_buffer,
        validate_since,
    ],
)
@pytest.mark.parametrize("value", [None, 5, b"emulator-5554", ["main"]])
def test_string_validators_reject_non_str(validator, value: object) -> None:
    with pytest.raises(InvalidArgument, match="must be a string"):
        validator(value)


def test_unicode_digits_and_letters_rejected() -> None:
    # \d and \w would accept these without re.ASCII; the device shell must not see them.
    with pytest.raises(InvalidArgument):
        validate_serial("emulator-" + ARABIC_5 * 4)
    with pytest.raises(InvalidArgument):
        validate_tag("T\N{LATIN SMALL LETTER E WITH ACUTE}g")


@pytest.mark.parametrize(("value", "ok"), [(1, True), (2000, True), (0, False), (2001, False)])
def test_int_range(value: int, ok: bool) -> None:
    if ok:
        assert validate_int_range(value, "lines", 1, 2000) == value
    else:
        with pytest.raises(InvalidArgument, match=r"^invalid lines: must be between 1 and 2000"):
            validate_int_range(value, "lines", 1, 2000)


@pytest.mark.parametrize("value", [True, False, 1.0, "10", None])
def test_int_range_rejects_non_int(value: object) -> None:
    with pytest.raises(InvalidArgument, match="must be an integer"):
        validate_int_range(value, "lines", 1, 2000)
