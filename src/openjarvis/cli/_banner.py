"""Startup banner — Oracle wordmark + tagline."""

from __future__ import annotations

# Plain text avoids Rich markup and backslash escaping issues; colour is
# applied at print time via a style argument.
_WORDMARK = (
    "   ___                  _      ",
    "  / _ \\ _ __ __ _  ___| | ___ ",
    " | | | | '__/ _` |/ __| |/ _ \\",
    " | |_| | | | (_| | (__| |  __/",
    "  \\___/|_|  \\__,_|\\___|_|\\___|",
)

_TAGLINE = "Personal AI, On Personal Devices"


def print_banner(quiet: bool = False) -> None:
    """Print the Oracle startup banner. No-op when quiet."""
    if quiet:
        return
    try:
        from rich.console import Console

        console = Console()
        for line in _WORDMARK:
            console.print(line, style="bold bright_blue", highlight=False, markup=False)
        console.print(f"      {_TAGLINE}", style="cyan", highlight=False, markup=False)
        console.print()
    except ImportError:
        for line in _WORDMARK:
            print(line)
        print(f"      {_TAGLINE}")
        print()
