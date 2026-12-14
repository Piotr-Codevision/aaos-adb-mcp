"""Tool: list_allowed_dumpsys_services."""

from __future__ import annotations

from ..allowlist import DUMPSYS_ALLOWLIST
from ..models import AllowedService, AllowedServiceList

NAME = "list_allowed_dumpsys_services"
TITLE = "List allowed dumpsys services"
# TODO(M4): when the dumpsys tool is registered, drop the "not available yet" sentence.
DESCRIPTION = " ".join(
    (
        "List the dumpsys services this server allows, as {services: [...]}.",
        "Each has an exact name, a one-line note and its output cap in characters.",
        "No adb call. Names are exact; anything not listed is refused.",
        "The dumpsys tool itself is not available in this version of the server.",
    )
)


def list_allowed_dumpsys_services() -> AllowedServiceList:
    return AllowedServiceList(
        services=[
            AllowedService(name=s.name, note=s.note, max_chars=s.max_chars)
            for s in DUMPSYS_ALLOWLIST.values()
        ]
    )
