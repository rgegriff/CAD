"""Discover and load parts under the `parts/` package.

A "part" is any subpackage of `parts/` that exposes a `build()` callable.

A part package may also be a *system* — several related part families in
one package sharing a facts module (see `parts/ikea_lack/`). Those
register under a dotted name, `ikea_lack.doorstop`, one per submodule that
defines its own `build()`.

Discovery never imports anything. It reads the source looking for a
top-level `def build(`, so `cad list` stays fast and a part that fails to
import still shows up in the listing instead of taking the whole command
down with it.
"""

from __future__ import annotations

import importlib
import os
import pkgutil
import re
from types import ModuleType

_BUILD_DEF = re.compile(r"^def build\(", re.MULTILINE)


def _defines_build(path: str) -> bool:
    """True if `path` declares a top-level build(), by source inspection."""
    try:
        with open(path, encoding="utf-8") as fh:
            return bool(_BUILD_DEF.search(fh.read()))
    except OSError:
        return False


def _families(pkg_dir: str, pkg_name: str) -> dict[str, str]:
    """Submodules of a part package that are parts in their own right."""
    found = {}
    for sub in pkgutil.iter_modules([pkg_dir]):
        if sub.ispkg or sub.name.startswith("_") or sub.name.startswith("test_"):
            continue
        if _defines_build(os.path.join(pkg_dir, f"{sub.name}.py")):
            found[f"{pkg_name}.{sub.name}"] = f"parts.{pkg_name}.{sub.name}"
    return found


def discover_parts() -> dict[str, str]:
    """Map part name -> import path for every part under `parts/`."""
    import parts

    found = {}
    for root in parts.__path__:
        for mod in pkgutil.iter_modules([root]):
            if not mod.ispkg:
                continue
            pkg_dir = os.path.join(root, mod.name)
            if _defines_build(os.path.join(pkg_dir, "__init__.py")):
                found[mod.name] = f"parts.{mod.name}"
            found.update(_families(pkg_dir, mod.name))
    return found


def load_part(name: str) -> ModuleType:
    """Import a part module by name and verify it exposes build()."""
    mod = importlib.import_module(f"parts.{name}")
    if not hasattr(mod, "build"):
        raise AttributeError(f"part '{name}' has no build() function")
    return mod
