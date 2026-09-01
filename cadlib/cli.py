"""`cad` command-line entry point: list | show | build | new | polyview | diff | holes."""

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

    from . import watcher

    name = args.name
    registry.load_part(name)  # validate it exists before we start looping

    def watched_dirs():
        # watcher.part_dirs returns absolute paths; print relative-to-project
        # paths (as before) when running from the project root.
        root = watcher.PARTS_ROOT.parent
        return [Path("cadlib")] + sorted(
            p.relative_to(root) if p.is_relative_to(root) else p
            for p in watcher.part_dirs(name)
        )

    def snapshot():
        return watcher.snapshot(set(watched_dirs()))

    def run():
        print(f"\n\033[2m--- python -m parts.{name} ---\033[0m")
        subprocess.run([sys.executable, "-m", f"parts.{name}"])

    run()
    last = snapshot()
    print(f"\nwatching {', '.join(str(d) for d in watched_dirs())} — save to refresh (Ctrl-C to stop)")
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
    from . import focus, polyview

    name = args.name or focus.read()
    if not name:
        args.parser.error(
            "no part given and none focused (cad focus <part>)"
        )
    return polyview.watch(
        name, components=args.components, heatmap=args.heatmap,
        diff=args.diff, tol=args.tol, overage=args.overage,
        animate=args.animate,
        steps_depth=(args.depth if args.steps else None),
    )


def cmd_diff(args) -> int:
    from . import diff

    text, _raw = diff.run(args.name, tess=args.tess, min_depth=args.tol)
    print(text)
    return 0


def cmd_holes(args) -> int:
    import numpy as np

    from . import holes

    axes = dict(holes.AXES_DEFAULT) if not args.only else {}
    for i, spec in enumerate(args.axis or []):
        v = np.array([float(t) for t in spec.split(",")])
        axes[f"A{i}({spec})"] = v / np.linalg.norm(v)
    center = {"none": False, "xy": "xy", "xyz": True}[args.center]
    mesh = holes.load_target(args.target, center=center)
    found = holes.census(
        mesh, axes, pitch=args.pitch, r_max=args.max_r
    )
    if args.vs:
        other = holes.census(
            holes.load_target(args.vs, center=center), axes,
            pitch=args.pitch, r_max=args.max_r,
        )
        print(holes.report_compare(found, other, labels=(args.target, args.vs)))
        return 0
    if args.patterns:
        from . import patterns

        print(patterns.describe_with_clearances(
            patterns.detect(found), mesh, standoff=args.standoff))
        return 0
    plain = [h for h in found if h.kind == "hole"]
    bores = [h for h in found if h.kind == "bore"]
    print(holes.report(plain, as_python=not args.no_python))
    if bores:
        from . import standards

        print(f"== bores ==  ({len(bores)})")
        for b in sorted(bores, key=lambda h: -h.bore_r):
            cl = standards.classify_bore(b.bore_r)
            tag = f"   ~ maybe {cl[0]}" if cl else ""
            print(f"  {b.status:7s} r={b.bore_r:.2f}  axis {b.axis_name}  "
                  f"t {b.t0:.2f} -> {b.t1:.2f}{tag}")
    sl = holes.slot_census(mesh, axes)
    if sl:
        print(holes.report_slots(sl))
    print(f"{len(plain)} holes, {len(bores)} bores, {len(sl)} slots")
    return 0


def cmd_serve(args) -> int:
    import asyncio
    import contextlib
    import subprocess
    import traceback
    from pathlib import Path

    import uvicorn

    from . import serve, watcher

    cache_dir = Path.home() / ".cache" / "cad" / "glb"
    app = serve.create_app(cache_dir=cache_dir)

    async def notify(msg: dict) -> None:
        label = msg.get("event"), msg.get("part")
        print(f"[serve] {label[0]}: {label[1]}", flush=True)
        if msg.get("event") == "updated":
            # watcher.rebuild() only reaches "updated" after it has already
            # rmtree'd scenes/<part> for this part — bump its generation so
            # an in-flight scene_manifest build (cadlib/serve.py) can detect
            # it raced a save and rebuild instead of serving stale geometry.
            part = msg.get("part")
            app.state.scene_gen[part] = app.state.scene_gen.get(part, 0) + 1
        await serve.broadcast(app, msg)

    async def pull_loop() -> None:
        repo = Path(__file__).resolve().parent.parent
        while True:
            await asyncio.sleep(60)
            proc = await asyncio.to_thread(
                subprocess.run,
                ["git", "-C", str(repo), "pull", "--ff-only", "--quiet"],
                capture_output=True, text=True,
            )
            if proc.returncode != 0:
                print(f"[serve] git pull failed: {proc.stderr.strip()}", flush=True)

    def _log_crash(task: asyncio.Task) -> None:
        # Background tasks (watch_loop / pull_loop) run for the life of the
        # server with no caller awaiting them — if one dies of anything but
        # cancellation, surface it loudly instead of failing silently while
        # HTTP keeps serving.
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
            print(f"[serve] task crashed: {tb}", flush=True)

    @contextlib.asynccontextmanager
    async def lifespan(_app):
        tasks = [asyncio.create_task(watcher.watch_loop(cache_dir, notify))]
        if args.pull:
            tasks.append(asyncio.create_task(pull_loop()))
        for t in tasks:
            t.add_done_callback(_log_crash)
        try:
            yield
        finally:
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    app.router.lifespan_context = lifespan

    # Spec: "It binds to the Tailscale interface only; the tailnet is the
    # security boundary." An explicit --host is used verbatim (no detection).
    host = args.host
    if host == "auto":
        host = "0.0.0.0"
        try:
            proc = subprocess.run(
                ["tailscale", "ip", "-4"], capture_output=True, text=True, timeout=5,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                host = proc.stdout.strip().splitlines()[0].strip()
        except Exception:
            pass
        if host == "0.0.0.0":
            print("[serve] tailscale IP not found — binding 0.0.0.0 (LAN-exposed)", flush=True)

    print(f"[serve] http://{host}:{args.port}  (cache: {cache_dir})", flush=True)
    uvicorn.run(app, host=host, port=args.port, log_level="warning")
    return 0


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
            [sys.executable, "-m", "ocp_vscode", "--host", args.host,
             "--port", str(args.port), "--control", "orbit", "--up", "Z"],
            stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
        )
        pidfile.write_text(str(proc.pid))

        def bound_addrs():
            if args.host not in ("0.0.0.0", "::"):
                return [args.host]
            try:
                import json

                out = subprocess.run(
                    ["ip", "-j", "-4", "addr"], capture_output=True, text=True, check=True
                ).stdout
                return [
                    a["local"]
                    for nic in json.loads(out)
                    if not nic["ifname"].startswith(("docker", "br-", "veth"))
                    for a in nic.get("addr_info", [])
                    if not a["local"].startswith("169.254.")
                ]
            except Exception:
                return ["127.0.0.1"]

        print(f"started OCP viewer (pid {proc.pid}) on {args.host}:{args.port}")
        print(f"  log:  {logpath}")
        for i, addr in enumerate(bound_addrs()):
            label = "  open:" if i == 0 else "       "
            print(f"{label} http://{addr}:{args.port}/viewer")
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


def cmd_whatis(args) -> int:
    from . import whatis

    print(whatis.run(args.name))
    return 0


def cmd_focus(args) -> int:
    from . import focus

    if args.clear:
        focus.clear()
        return 0
    if args.name:
        focus.write(args.name)
        print(f"focused on '{args.name}'")
        return 0
    current = focus.read()
    if current:
        print(current)
    else:
        print("no part focused")
    return 0


def cmd_steps(args) -> int:
    from cadlib import focus, steps

    name = args.name or focus.read()
    if not name:
        args.parser.error(
            "no part given and none focused (cad focus <part>)"
        )
    res = steps.capture(name, depth=args.depth)
    if args.json:
        import json

        print(json.dumps(steps.to_json(res), indent=1))
    else:
        print(steps.format_tree(res))
    return 0 if res.error is None else 1


def cmd_decks(args) -> int:
    from . import decks, holes

    center = {"none": False, "xy": "xy", "xyz": True}[args.center]
    mesh = holes.load_target(args.target, center=center)
    axis = tuple(float(t) for t in args.axis.split(",")) if "," in args.axis \
        else {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[args.axis.lower()]
    print(decks.deck_report(mesh, axis))
    return 0


def cmd_drift(args) -> int:
    from . import decks, holes

    center = {"none": False, "xy": "xy", "xyz": True}[args.center]
    mesh = holes.load_target(args.target, center=center)
    axis = tuple(float(t) for t in args.axis.split(",")) if "," in args.axis \
        else {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[args.axis.lower()]
    print(decks.drift_report(mesh, axis, pitch=args.pitch))
    return 0


def cmd_profile(args) -> int:
    from . import profile

    print(profile.run(
        args.target, args.axis, args.station, cq_out=args.cq,
        tol=args.tol, min_area=args.min_area,
        center={"none": False, "xy": "xy", "xyz": True}[args.center],
    ))
    return 0


def cmd_verify(args) -> int:
    from . import verify

    text, ok = verify.run(args.name)
    print(text)
    return 0 if ok else 1


def cmd_cavity(args) -> int:
    from . import cavity

    def vec(s):
        return tuple(float(t) for t in s.split(","))

    caps = []
    for spec in args.cap or []:
        vals = vec(spec)
        if len(vals) != 7:
            print(f"--cap wants px,py,pz,nx,ny,nz,r — got {spec!r}")
            return 1
        caps.append((vals[0:3], vals[3:6], vals[6]))
    center = {"none": False, "xy": "xy", "xyz": True}[args.center]
    print(cavity.run(
        args.target, seed=vec(args.seed), axis=vec(args.axis), caps=caps,
        pitch=args.pitch, r_min=args.rmin, close_r=args.close, step=args.step,
        center=center, out=args.out, guts=args.guts, figures=args.figures,
    ))
    return 0


def cmd_views(args) -> int:
    from . import holes as H
    from . import patterns, views

    center = {"none": False, "xy": "xy", "xyz": True}[args.center]
    mesh = H.load_target(args.target, center=center)
    aux = views.aux_normals(mesh)
    groups = []
    if not args.no_holes:
        axes = dict(H.AXES_DEFAULT)
        for i, nv in enumerate(aux):
            axes[f"AUX{i + 1}"] = nv
        groups = patterns.detect(H.census(mesh, axes))
    stem = Path(args.target).stem if "/" in args.target or "." in args.target \
        else args.target
    out = args.out or f"build/views/{stem}"
    cuts = tuple(args.cut) if args.cut else "auto"
    for p in views.make_views(mesh, groups, stem, out, cuts=cuts, aux=aux):
        print(p)
    return 0


def cmd_scaffold(args) -> int:
    from . import scaffold

    written = scaffold.emit(args.name, args.ref, root=args.dir)
    print(f"scaffolded part '{args.name}':")
    for p in written:
        print(f"  {p}")
    print("\nnext: write _body() in "
          f"{args.dir}/{args.name}/__init__.py, fill the purpose column in "
          "features.md, then `cad verify` + `cad diff` close the loop.")
    return 0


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

    p_focus = sub.add_parser("focus", help="set or show the current focused part")
    p_focus.add_argument("name", nargs="?", default=None,
                         help="part name to focus on")
    p_focus.add_argument("--clear", action="store_true",
                         help="clear the focused part")
    p_focus.set_defaults(func=cmd_focus)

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

    p_serve = sub.add_parser("serve", help="serve parts as GLB for the phone app")
    p_serve.add_argument(
        "--host", default="auto",
        help="bind address (default: auto — resolves this machine's Tailscale "
             "IPv4 via `tailscale ip -4`; falls back to 0.0.0.0 if tailscale "
             "is unavailable). Pass an explicit address to use it verbatim.",
    )
    p_serve.add_argument("--port", type=int, default=8788)
    p_serve.add_argument("--pull", action="store_true",
                         help="git pull --ff-only every 60s (homelab mode)")
    p_serve.set_defaults(func=cmd_serve)

    p_viewer = sub.add_parser("viewer", help="start/stop the OCP CAD Viewer")
    p_viewer.add_argument("action", choices=["start", "stop", "status"])
    p_viewer.add_argument("--port", type=int, default=3939, help="viewer port (default: 3939)")
    p_viewer.add_argument("--host", default="0.0.0.0", help="viewer bind host (default: 0.0.0.0)")
    p_viewer.set_defaults(func=cmd_viewer)

    p_pv = sub.add_parser(
        "polyview", help="native desktop preview (polyscope) with live reload"
    )
    p_pv.add_argument("name", nargs="?", default=None,
                      help="part name (default: current focused part)")
    p_pv.add_argument(
        "--components", action="store_true",
        help="also register the part's components() as toggleable structures",
    )
    p_pv.add_argument(
        "--animate", action="store_true",
        help="animated mechanism view driven by the part's animation() contract",
    )
    p_pv.add_argument(
        "--heatmap", action="store_true",
        help="color the part by distance to its first STL reference",
    )
    p_pv.add_argument(
        "--diff", action="store_true",
        help="overlay signed deviation blobs vs the reference (red=added, blue=missing)",
    )
    p_pv.add_argument("--tol", type=float, default=0.1, help="tessellation tol (mm)")
    p_pv.add_argument(
        "--overage", type=float, nargs="?", const=0.1, default=None, metavar="T",
        help="optical A/B: opaque magenta replica under the reference inflated "
             "T mm (default 0.1) — surviving magenta is real excess; flip the "
             "under: pair on in the tree for missing material",
    )
    p_pv.add_argument(
        "--steps", action="store_true",
        help="render the feature tree (cadlib.steps) as nested polyscope "
             "groups instead of build() — composes its own scene, other "
             "overlays above are ignored",
    )
    p_pv.add_argument(
        "--depth", type=int, default=1,
        help="with --steps: levels of public helper calls to expand (default 1)",
    )
    p_pv.set_defaults(func=cmd_polyview)

    p_diff = sub.add_parser(
        "diff", help="signed deviation vs the part's reference STL, clustered + attributed"
    )
    p_diff.add_argument("name")
    p_diff.add_argument("--tol", type=float, default=0.15,
                        help="min blob depth in mm (default 0.15)")
    p_diff.add_argument("--tess", type=float, default=0.05,
                        help="tessellation tol (mm)")
    p_diff.set_defaults(func=cmd_diff)

    p_holes = sub.add_parser(
        "holes", help="cylindrical-hole census of an STL/STEP file or a part"
    )
    p_holes.add_argument("target", help="mesh path or part name")
    p_holes.add_argument("--axis", action="append",
                         help="extra sweep axis as 'x,y,z' (repeatable)")
    p_holes.add_argument("--only", action="store_true",
                         help="sweep only the --axis directions, skip X/Y/Z")
    p_holes.add_argument("--center", default="xy", choices=["none", "xy", "xyz"],
                         help="mesh centering frame (default xy)")
    p_holes.add_argument("--pitch", type=float, default=0.1,
                         help="section spacing in mm (default 0.1)")
    p_holes.add_argument("--max-r", type=float, default=6.5,
                         help="ignore circles larger than this radius")
    p_holes.add_argument("--no-python", action="store_true",
                         help="skip the paste-ready python block")
    p_holes.add_argument("--vs", metavar="OTHER",
                         help="compare against another mesh/part: report "
                              "status/depth mismatches and unmatched holes")
    p_holes.add_argument("--patterns", action="store_true",
                         help="group the census into mirror/rect/line patterns, "
                              "with standards claims + posed clearance envelopes")
    p_holes.add_argument("--standoff", type=float, default=0.0,
                         help="envelope standoff height for clearance checks (mm)")
    p_holes.set_defaults(func=cmd_holes)

    p_views = sub.add_parser(
        "views", help="annotated SVG sheets: top/bottom/front/side + auto cutaways"
    )
    p_views.add_argument("target", help="mesh path or part name")
    p_views.add_argument("--out", help="output dir (default build/views/<stem>)")
    p_views.add_argument("--cut", action="append", choices=["x", "y", "z"],
                         help="force a cutaway on this axis (repeatable)")
    p_views.add_argument("--no-holes", action="store_true",
                         help="skip the hole census annotations")
    p_views.add_argument("--center", default="xy", choices=["none", "xy", "xyz"])
    p_views.set_defaults(func=cmd_views)

    p_sc = sub.add_parser(
        "scaffold", help="emit a part package's measured-facts layer from a mesh"
    )
    p_sc.add_argument("name", help="new part name")
    p_sc.add_argument("ref", help="reference mesh path")
    p_sc.add_argument("--dir", default="parts", help="parent dir (default parts)")
    p_sc.set_defaults(func=cmd_scaffold)

    p_wi = sub.add_parser(
        "whatis", help="explain the face selected in polyview: nearest features "
                       "on part AND reference, stacks compared"
    )
    p_wi.add_argument("name", nargs="?", default=None,
                      help="part name (default: polyview's current part)")
    p_wi.set_defaults(func=cmd_whatis)

    p_st = sub.add_parser(
        "steps", help="feature tree of a part's build(): named intermediates + source lines"
    )
    p_st.add_argument("name", nargs="?", default=None,
                      help="part name (default: current focused part)")
    p_st.add_argument("--depth", type=int, default=1,
                      help="levels of public helper calls to expand (0 = none)")
    p_st.add_argument("--json", action="store_true", help="machine-readable tree")
    p_st.set_defaults(func=cmd_steps)

    p_dk = sub.add_parser(
        "decks", help="planar deck levels by height: base/pad tops, roofs, floors"
    )
    p_dk.add_argument("target")
    p_dk.add_argument("--axis", default="z", help="z | x | y | nx,ny,nz")
    p_dk.add_argument("--center", default="xy", choices=["none", "xy", "xyz"])
    p_dk.set_defaults(func=cmd_decks)

    p_dr = sub.add_parser(
        "drift", help="drafted faces: axis-aligned outline edges drifting across stations"
    )
    p_dr.add_argument("target")
    p_dr.add_argument("--axis", default="z", help="z | x | y | nx,ny,nz")
    p_dr.add_argument("--pitch", type=float, default=0.5, help="station spacing (mm)")
    p_dr.add_argument("--center", default="xy", choices=["none", "xy", "xyz"])
    p_dr.set_defaults(func=cmd_drift)

    p_prof = sub.add_parser(
        "profile", help="section recipe: lines+arcs of any mesh at a station, "
                        "--cq for paste-ready construction tables"
    )
    p_prof.add_argument("target", help="mesh path or part name")
    p_prof.add_argument("axis", help="x | y | z | nx,ny,nz")
    p_prof.add_argument("station", type=float, help="position along the axis (mm)")
    p_prof.add_argument("--cq", action="store_true",
                        help="emit (\"L\"/\"A\") tables for the _path() builder")
    p_prof.add_argument("--tol", type=float, default=0.08, help="fit tolerance (mm)")
    p_prof.add_argument("--min-area", type=float, default=5.0,
                        help="skip loops smaller than this (mm2)")
    p_prof.add_argument("--center", default="xy", choices=["none", "xy", "xyz"])
    p_prof.set_defaults(func=cmd_profile)

    p_ver = sub.add_parser(
        "verify", help="run a part's interfaces.py checks against its build"
    )
    p_ver.add_argument("name")
    p_ver.set_defaults(func=cmd_verify)

    p_cav = sub.add_parser(
        "cavity", help="recover an internal cavity: fluid-domain STL + "
                       "fitted station profiles of the pre-guts hollow"
    )
    p_cav.add_argument("target", help="mesh path or part name")
    p_cav.add_argument("--seed", required=True, metavar="X,Y,Z",
                       help="a point inside the cavity")
    p_cav.add_argument("--axis", default="0,0,1", metavar="X,Y,Z",
                       help="station-march direction (default +Z)")
    p_cav.add_argument("--cap", action="append", metavar="PX,PY,PZ,NX,NY,NZ,R",
                       help="disk lid over a big opening (repeatable)")
    p_cav.add_argument("--pitch", type=float, default=0.2, help="voxel size (mm)")
    p_cav.add_argument("--rmin", type=float, default=1.2,
                       help="min passage half-width; narrower passages are "
                            "sealed so drillings can't leak (default 1.2)")
    p_cav.add_argument("--close", type=float, default=1.5,
                       help="station closing radius: guts thinner than ~2x "
                            "this are erased from the hollow (default 1.5)")
    p_cav.add_argument("--step", type=float, default=1.0,
                       help="station spacing (mm)")
    p_cav.add_argument("--center", default="xy", choices=["none", "xy", "xyz"])
    p_cav.add_argument("--out", help="cavity STL path (default build/<stem>_cavity.stl)")
    p_cav.add_argument("--guts", action="store_true",
                       help="also chain the solids INSIDE the hollow (cores, "
                            "vanes, bars) into per-track station tables")
    p_cav.add_argument("--figures", action="store_true",
                       help="print gut tracks as paste-ready declare() "
                            "figures instead of raw station tables")
    p_cav.set_defaults(func=cmd_cavity)

    args = parser.parse_args(argv)
    args.parser = parser
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
