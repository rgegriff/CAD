"""Ambient "current part" focus file.

Allows `cad steps` and `cad polyview` to default to a focused part,
and writes the focused part from `cad polyview` for quick context reuse.
"""

from __future__ import annotations

from pathlib import Path

FOCUS_FILE = Path.home() / ".cache" / "cad" / "focus"


def read(path: Path | None = None) -> str | None:
    """Read the focused part name, or None if missing/empty."""
    path = path or FOCUS_FILE
    try:
        content = path.read_text().strip()
        return content if content else None
    except FileNotFoundError:
        return None


def write(name: str, path: Path | None = None) -> None:
    """Write the focused part name, validating against registry.

    Raises ValueError if the part does not exist.
    """
    from cadlib import registry

    path = path or FOCUS_FILE
    parts = registry.discover_parts()
    if name not in parts:
        raise ValueError(f"unknown part: {name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(name)


def clear(path: Path | None = None) -> None:
    """Clear the focused part (idempotent)."""
    path = path or FOCUS_FILE
    path.unlink(missing_ok=True)
