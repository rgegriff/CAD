"""`cad` command-line entry point: list | show | build | new | polyview."""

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


def cmd_polyview(args) -> int:
    from . import polyview

    return polyview.watch(
        args.name, components=args.components, heatmap=args.heatmap, tol=args.tol
    )


def cmd_viewer(args) -> int:
    import os
    import signal
    import subprocess
    import sys

    pidfile = Path.home() / ".cache" / "cad" / "ocp_viewer.pid"

    def running_pid():
        if pidfile.exists():
            try:
                pid = int(pidfile.read_text().strip())
                os.kill(pid, 0)  # raises if the process is gone
                return pid
            except (ValueError, ProcessLookupError, PermissionError):
                pidfile.unlink(missing_ok=True)
        return None

    if args.action == "status":
        pid = running_pid()
        print(f"OCP viewer running (pid {pid})" if pid else "OCP viewer not running")
        return 0

    if args.action == "start":
        if pid := running_pid():
            print(f"OCP viewer already running (pid {pid}). `cad viewer stop` first to restart.")
            return 0
        pidfile.parent.mkdir(parents=True, exist_ok=True)
        logpath = pidfile.with_name("ocp_viewer.log")
        log = open(logpath, "w")
        proc = subprocess.Popen(
            [sys.executable, "-m", "ocp_vscode",
             "--port", str(args.port), "--control", "orbit", "--up", "Z"],
            stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
        )
        pidfile.write_text(str(proc.pid))
        print(f"started OCP viewer (pid {proc.pid}) on port {args.port}")
        print(f"  log:  {logpath}")
        print(f"  open: http://127.0.0.1:{args.port}/viewer  (if it doesn't auto-open)")
        return 0

    if args.action == "stop":
        pid = running_pid()
        if not pid:
            print("OCP viewer not running")
            return 0
        try:
            os.killpg(os.getpgid(pid), signal.SIGTERM)  # kill the whole session
        except ProcessLookupError:
            pass
        pidfile.unlink(missing_ok=True)
        print(f"stopped OCP viewer (pid {pid})")
        return 0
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

    p_viewer = sub.add_parser("viewer", help="start/stop the OCP CAD Viewer")
    p_viewer.add_argument("action", choices=["start", "stop", "status"])
    p_viewer.add_argument("--port", type=int, default=3939, help="viewer port (default: 3939)")
    p_viewer.set_defaults(func=cmd_viewer)

    p_pv = sub.add_parser(
        "polyview", help="native desktop preview (polyscope) with live reload"
    )
    p_pv.add_argument("name")
    p_pv.add_argument(
        "--components", action="store_true",
        help="also register the part's components() as toggleable structures",
    )
    p_pv.add_argument(
        "--heatmap", action="store_true",
        help="color the part by distance to its first STL reference",
    )
    p_pv.add_argument("--tol", type=float, default=0.1, help="tessellation tol (mm)")
    p_pv.set_defaults(func=cmd_polyview)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
