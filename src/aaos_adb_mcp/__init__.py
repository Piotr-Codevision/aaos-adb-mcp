"""aaos-adb-mcp: read-only MCP server for Android Automotive devices over adb."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("aaos-adb-mcp")
except PackageNotFoundError:  # running from a source tree without install
    __version__ = "0.0.0"
