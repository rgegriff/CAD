"""`cad` command-line entry point: list | show | build | new."""

from __future__ import annotations

import argparse
from pathlib import Path

from . import export, preview, registry


def cmd_list(_args) -> int:
    parts = registry.discover_parts()
    if not parts:
        print("No parts yet. Create one with:  cad new <name>")
        return 0
    print("Parts:")
    for name in sorted(parts):
        print(f"  - {name}")
    return 0


def cmd_show(args) -> int:
    mod = registry.load_part(args.name)
    # A part may define its own show() (e.g. to overlay reference meshes).
    if hasattr(mod, "show"):
        mod.show()
        return 0
    try:
        obj = mod.build()
    except NotImplementedError:
        print(f"part '{args.name}': build() not implemented yet.")
        return 0
    preview.show(obj)
    return 0


def cmd_build(args) -> int:
    names = args.names or sorted(registry.discover_parts())
    if not names:
        print("No parts to build.")
        return 0
    for name in names:
        mod = registry.load_part(name)
        try:
            obj = mod.build()
        except NotImplementedError:
            print(f"skip '{name}': build() not implemented yet.")
            continue
        dxf_obj = mod.dxf() if hasattr(mod, "dxf") else None
        written = export.export_part(
            obj, name, outdir=args.out, formats=tuple(args.formats), dxf_obj=dxf_obj
        )
        print(f"{name}: " + ", ".join(str(p) for p in written))
    return 0


def cmd_watch(args) -> int:
    import subprocess
    import sys
    import time

    name = args.name
    registry.load_part(name)  # validate it exists before we start looping
    watched = [Path("cadlib"), Path("parts") / name]

    def snapshot():
        return {
            f: f.stat().st_mtime
            for d in watched
            for f in d.rglob("*.py")
            if f.exists()
        }

    def run():
        print(f"\n\033[2m--- python -m parts.{name} ---\033[0m")
        subprocess.run([sys.executable, "-m", f"parts.{name}"])

    run()
    last = snapshot()
    print(f"\nwatching {', '.join(str(d) for d in watched)} — save to refresh (Ctrl-C to stop)")
    try:
        while True:
            time.sleep(0.4)
            cur = snapshot()
            if cur != last:
                last = cur
                time.sleep(0.15)  # let the editor finish writing
                run()
                last = snapshot()
    except KeyboardInterrupt:
        print("\nstopped watching.")
    return 0


_PART_INIT = '''\
"""{name} — implement build() to model this part."""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq


@dataclass
class Params:
    # Add your named dimensions (mm) here.
    pass


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    raise NotImplementedError("Implement build() for {name}.")
'''

_PART_TEST = '''\
import pytest

from cadlib import testing
from parts.{name} import Params, build


def test_builds_valid():
    try:
        obj = build(Params())
    except NotImplementedError:
        pytest.skip("build() not implemented yet")
    testing.assert_valid_solid(obj)
'''


def cmd_new(args) -> int:
    name = args.name
    root = Path("parts") / name
    if root.exists():
        print(f"part '{name}' already exists at {root}")
        return 1
    root.mkdir(parents=True)
    (root / "__init__.py").write_text(_PART_INIT.format(name=name))
    (root / f"test_{name}.py").write_text(_PART_TEST.format(name=name))
    print(f"created part '{name}':")
    print(f"  {root}/__init__.py   <- implement build() here")
    print(f"  {root}/test_{name}.py")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="cad", description="CadQuery project tool")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="list parts").set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="preview a part in the OCP CAD Viewer")
    p_show.add_argument("name")
    p_show.set_defaults(func=cmd_show)

    p_build = sub.add_parser("build", help="export part(s) to disk")
    p_build.add_argument("names", nargs="*", help="part names (default: all)")
    p_build.add_argument("--out", default="build", help="output dir (default: build)")
    p_build.add_argument(
        "--formats", nargs="+", default=list(export.DEFAULT_FORMATS), help="e.g. step stl 3mf dxf"
    )
    p_build.set_defaults(func=cmd_build)

    p_new = sub.add_parser("new", help="scaffold a new part")
    p_new.add_argument("name")
    p_new.set_defaults(func=cmd_new)

    p_watch = sub.add_parser("watch", help="re-run a part's preview on every save")
    p_watch.add_argument("name")
    p_watch.set_defaults(func=cmd_watch)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
