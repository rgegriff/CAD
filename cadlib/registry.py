"""Discover and load parts under the `parts/` package.

A "part" is any subpackage of `parts/` that exposes a `build()` callable.
"""

from __future__ import annotations

import importlib
import pkgutil
from types import ModuleType


def discover_parts() -> dict[str, str]:
    """Map part name -> import path for every subpackage of `parts/`."""
    import parts

    found = {}
    for mod in pkgutil.iter_modules(parts.__path__):
        if mod.ispkg:
            found[mod.name] = f"parts.{mod.name}"
    return found


def load_part(name: str) -> ModuleType:
    """Import a part module by name and verify it exposes build()."""
    mod = importlib.import_module(f"parts.{name}")
    if not hasattr(mod, "build"):
        raise AttributeError(f"part '{name}' has no build() function")
    return mod
