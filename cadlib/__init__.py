"""Shared CadQuery tooling: preview, STL references, export, part registry, tests."""

__all__ = ["show", "export_part"]

# Lazy re-exports (PEP 562 module __getattr__): `cadlib.export` imports
# cadquery/OCC at module scope, and importing ANY cadlib submodule always
# runs this __init__.py first — an eager `from .export import export_part`
# here would mean `cad serve` (cadlib.cli:main -> `from . import serve`)
# pulls in cadquery at process startup regardless of what serve.py itself
# imports, stalling the event loop and pinning that memory for the process's
# life. Deferring these two to first use keeps `import cadlib.<anything>`
# itself cadquery-free; cadlib.serve's regression test
# (test_importing_serve_does_not_pull_in_cadquery) covers this end to end.


def __getattr__(name):
    if name == "show":
        from .preview import show
        return show
    if name == "export_part":
        from .export import export_part
        return export_part
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
