"""Native desktop preview on polyscope — prototype alternative to the
browser-tab OCP viewer.

Why: the browser viewer rides a websocket with a 1MB frame limit, loses
frontend state on tab reloads, and inherits tab lifecycle problems.
Polyscope is a native GL window with a built-in structure tree (per-part
visibility toggles), real transparency, and scalar fields on meshes — which
turns the deviation heatmap into a live overlay instead of a matplotlib PNG.

Workflow: `cad polyview <part>` opens the window, renders the part over its
translucent STL references, and watches the part's source directory; every
save rebuilds in a worker thread and swaps the meshes in place — the window
never closes. Flags:

    --components   also register each entry of the part's components() as a
                   toggleable structure (hidden by default; flip them on in
                   the tree to inspect the decomposition)
    --animate      animated mechanism view instead of build(): the part's
                   animation() bodies are tessellated once and re-posed every
                   frame with rigid 4x4s from its animation_frame(), driven
                   by a play button + sliders from animation_controls()
    --heatmap      color the part by |distance| to its first STL reference
                   (adds ~10-30s per rebuild for the proximity query)
    --diff         overlay signed-deviation sites vs the first STL reference
                   (red = added material, blue = missing; cadlib.diff)
    --overage T    optical A/B review: replica opaque magenta under the
                   reference, opaque gold and inflated T mm along its
                   normals — surviving magenta is proud of the reference
                   by more than T (no z-fighting false patches). The
                   inverse "under:" pair (missing material) is registered
                   disabled; flip it on in the structure tree.
    --steps        feature-tree view instead of build(): every named
                   intermediate from cadlib.steps.capture_module, nested
                   as polyscope groups mirroring the tree's own nesting
                   (cadlib.scene.compose_steps); toggle any node on to see
                   it in place. Composes its own scene — the other
                   overlays above are ignored when this is set. --depth N
                   sets how many levels of public helper calls expand into
                   the tree (default 1; 0 = build() only).
    --tol          tessellation tolerance in mm (default 0.1)

Prototype limits: reloads re-import only the part's own package (edit cadlib
and you'll want a restart); STEP references are skipped; heatmap needs an
STL reference.
"""

from __future__ import annotations

import importlib
import json
import os
import pickle
import subprocess
import sys
import time
import traceback
from pathlib import Path

import numpy as np

from cadlib import scene as scenelib
from cadlib.bus import Bus, BusBusy
from cadlib.stepplan import ps_name as _ps_name

# Agent/automation bridge: the window dumps its state here about once a
# second, and drains commands dropped into the inbox. This is what lets
# Claude see what you're looking at (screenshot) and read your toggles.
STATE_DIR = Path.home() / ".cache" / "cad"
STATE_FILE = STATE_DIR / "polyview_state.json"
CMD_FILE = STATE_DIR / "polyview_cmd.json"
VIEWS_FILE = STATE_DIR / "polyview_views.json"    # named camera bookmarks
# Live socket for the nvim plugin (cadlib/bus.py): non-blocking Unix socket,
# commands + events (hello/selection/scene/state/bye), no polling.
SOCK_FILE = STATE_DIR / "polyview.sock"

RED = (0.90, 0.20, 0.16)
BLUE = (0.16, 0.42, 0.90)


def _element_to_dict(e: scenelib.SceneElement) -> dict:
    """SceneElement -> the dict shape _apply_scene expects."""
    return dict(name=e.name, V=e.verts, F=e.faces, color=e.color,
                alpha=e.alpha, enabled=e.enabled, group=e.group)


def _build_scene(mod, components: bool, heatmap: bool, tol: float,
                 diff: bool = False, overage: float | None = None,
                 animate: bool = False, steps_depth: int | None = None) -> list[dict]:
    """Worker-thread half: rebuild the part and tessellate everything.

    Composition (part + refs + components, and the overage A/B pair) is
    shared with cadlib.scene; heatmap and diff overlays stay here — they're
    polyview-only for now (v2 for the shared scene-modes composer)."""
    mod = importlib.reload(mod)

    if steps_depth is not None:
        # Feature-tree mode composes its own scene from cadlib.steps +
        # cadlib.scene.compose_steps — none of the other overlays apply to
        # it (they all measure the BUILT part against a reference), so they
        # are silently ignored here; the flag threading in watch()/
        # _worker_main still passes them through unconditionally, same as
        # animate, so the guard lives at this single call site instead of
        # being duplicated at both.
        if animate or heatmap or diff or overage is not None:
            print("steps mode composes its own scene — other overlays ignored")
        from cadlib import steps as stepslib

        res = stepslib.capture_module(mod, depth=steps_depth)
        if res.error:
            print(res.error)          # partial tree still renders below
        out = [_element_to_dict(e) for e in scenelib.compose_steps(res, tol)]
        from cadlib.meshops import _stl_as_trimesh

        for r in scenelib._stl_refs(mod):
            tm = _stl_as_trimesh(r, center="xy")
            out.append(dict(
                name=f"ref:{Path(r).stem[:32]}", V=np.asarray(tm.vertices),
                F=np.asarray(tm.faces), color=scenelib.GOLD, alpha=0.35,
            ))
        return out

    if animate:
        # animation() bodies instead of build(): local frames, tessellated
        # once here — the window re-poses them per frame with rigid 4x4s.
        # Every other overlay measures the BUILT part against a reference,
        # so none of them apply in this mode; the gold STL refs still do.
        from cadlib.meshops import _stl_as_trimesh

        scene = []
        for i, (nm, v) in enumerate(mod.animation().items()):
            av, af = scenelib._to_arrays(v, tol)
            scene.append(dict(
                name=f"anim:{nm}", V=av, F=af,
                color=scenelib.PALETTE[i % len(scenelib.PALETTE)], alpha=1.0,
            ))
        for r in scenelib._stl_refs(mod):
            tm = _stl_as_trimesh(r, center="xy")
            scene.append(dict(
                name=f"ref:{Path(r).stem[:32]}", V=np.asarray(tm.vertices),
                F=np.asarray(tm.faces), color=scenelib.GOLD, alpha=0.35,
            ))
        return scene

    obj = mod.build()
    V, F = scenelib._to_arrays(obj, tol)
    refs = scenelib._stl_refs(mod)

    if overage is not None:
        # Optical A/B (George's technique): both meshes OPAQUE, replica in
        # screaming magenta under an opaque gold reference — anywhere the
        # replica pokes out reads instantly. The reference is inflated
        # `overage` mm along vertex normals so coincident surfaces don't
        # z-fight into false patches: surviving magenta is genuinely proud
        # by more than the threshold. The inverse pair (missing material:
        # inflated replica in gold over a magenta reference) is registered
        # disabled — flip the two "under:" structures on in the tree.
        elements = scenelib._compose_overage(V, F, mod, refs, overage)
        if elements is not None:
            return [_element_to_dict(e) for e in elements]
        # no STL reference: fall through to the normal full-scene view,
        # same no-op-without-a-ref behavior as before the extraction

    scene = [_element_to_dict(e) for e in
             scenelib._compose_full(V, F, mod, refs, tol, components)]

    if refs and heatmap:
        import trimesh

        from cadlib.meshops import _stl_as_trimesh

        ref = _stl_as_trimesh(refs[0], center="xy")
        scene[0]["scalar"] = np.abs(trimesh.proximity.signed_distance(ref, V))

    if diff and refs:
        import trimesh

        from cadlib import diff as diffmod
        from cadlib.meshops import _cq_as_trimesh, _stl_as_trimesh

        rep = _cq_as_trimesh(obj, min(tol, 0.05))
        kit = _stl_as_trimesh(refs[0], center="xy")
        added, missing = diffmod.signed_diff(rep, kit)
        for label, dm, other, color in (
            ("diff:added", added, kit, RED),
            ("diff:missing", missing, rep, BLUE),
        ):
            bl = diffmod.sites(dm, other)
            if not bl:
                continue
            m = trimesh.util.concatenate([b["mesh"] for b in bl])
            scene.append(dict(
                name=label, V=np.asarray(m.vertices),
                F=np.asarray(m.faces), color=color, alpha=0.9,
            ))
    return scene


def _apply_scene(ps, scene: list[dict], prev_names: list[str] = ()) -> list[str]:
    """GL-thread half: swap all registered structures for the new build,
    preserving per-structure state the user set in the GUI (visibility
    toggles, edge width, transparency) across the swap. Also rebuilds the
    polyscope group tree from each element's `group` path (steps mode;
    absent/None elsewhere) so the structure panel nests by feature-tree
    parentage instead of listing everything flat."""
    keep: dict = {}
    for n in prev_names:
        try:
            m = ps.get_surface_mesh(n)
            keep[n] = {
                "enabled": m.is_enabled(),
                "edge_width": m.get_edge_width(),
                "transparency": m.get_transparency(),
            }
        except Exception:
            pass
    ps.remove_all_structures()
    ps.remove_all_groups()

    groups: dict[str, object] = {}

    def group(path: str):
        g = groups.get(path)
        if g is None:
            g = ps.create_group(path)
            groups[path] = g
            if "/" in path:
                group(path.rsplit("/", 1)[0]).add_child_group(g)
        return g

    names = []
    for s in scene:
        ps_name = _ps_name(s["name"])
        k = keep.get(ps_name, {})
        m = ps.register_surface_mesh(
            ps_name, s["V"], s["F"], smooth_shade=True,
            color=s["color"],
            transparency=k.get("transparency", s["alpha"]),
            enabled=k.get("enabled", s.get("enabled", True)),
        )
        if "edge_width" in k:
            m.set_edge_width(k["edge_width"])
        if s.get("scalar") is not None:
            m.add_scalar_quantity(
                "deviation_mm", s["scalar"], enabled=True,
                cmap="reds", vminmax=(0.0, 2.0),
            )
        parent = s.get("group")
        if parent:
            group(parent).add_child_structure(m)
        names.append(ps_name)
    return names


def _load_views(part: str) -> dict:
    try:
        return json.loads(VIEWS_FILE.read_text()).get(part, {})
    except Exception:
        return {}


def _save_views(part: str, views: dict) -> None:
    try:
        allviews = json.loads(VIEWS_FILE.read_text())
    except Exception:
        allviews = {}
    allviews[part] = views
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    VIEWS_FILE.write_text(json.dumps(allviews, indent=1))


def _read_selection(ps) -> dict | None:
    """Current polyscope selection as {"structure", "index", "position"}, or
    None if nothing is selected. Shared by `_write_state` (the 0.5s dump/
    broadcast) and `watch()`'s per-frame selection-changed check, so the
    bus's "selection" event and the state payload's "selection" key are
    always built from the same fields."""
    try:
        if not ps.have_selection():
            return None
        sel = ps.get_selection()
        pos = getattr(sel, "position", None)
        return {
            "structure": getattr(sel, "structure_name", str(sel)),
            "index": getattr(sel, "local_index", None),
            "position": None if pos is None else [round(float(v), 4) for v in pos],
        }
    except Exception:
        return None


def _write_state(ps, part: str, names: list[str], ui: dict | None = None) -> dict:
    """Build the state payload, write it to STATE_FILE, and return it — the
    return value is what `watch()` broadcasts as the bus's "state" event
    (same dict, no recomputation), so late-connecting clients sync their
    structure list from its "structures" map."""
    state: dict = {"part": part, "t": time.time(), "structures": {}}
    for n in names:
        try:
            state["structures"][n] = ps.get_surface_mesh(n).is_enabled()
        except Exception:
            pass
    try:
        state["view"] = json.loads(ps.get_view_as_json())
    except Exception:
        pass
    sel = _read_selection(ps)
    if sel is not None:
        state["selection"] = sel
    if ui:
        a, b = ui.get("measure_A"), ui.get("measure_B")
        if a is not None or b is not None:
            m: dict = {}
            if a is not None:
                m["A"] = [round(float(v), 4) for v in a]
            if b is not None:
                m["B"] = [round(float(v), 4) for v in b]
            if a is not None and b is not None:
                d = np.subtract(b, a)
                m["dist"] = round(float(np.linalg.norm(d)), 4)
                m["delta"] = [round(float(v), 4) for v in d]
            state["measure"] = m
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=1))
    return state


def _dispatch_commands(ps, part: str, views: dict, ui: dict, cmds: list[dict]) -> None:
    """Apply a batch of already-parsed commands, one at a time, from either
    source — the file inbox (`_handle_commands`) or the bus (`watch()`'s
    per-frame `bus.poll()`): [{"cmd": "screenshot", "path": ...},
    {"cmd": "toggle", "name": ..., "enabled": bool},
    {"cmd": "set_view", "view": {...}},
    {"cmd": "save_view", "name": ...}, {"cmd": "goto_view", "name": ...},
    {"cmd": "measure", "A": [x,y,z], "B": [x,y,z]} (either end optional),
    {"cmd": "measure_clear"}]. A bad command is logged and skipped — the
    rest of the batch still runs."""
    for c in cmds:
        try:
            if c["cmd"] == "screenshot":
                ps.screenshot(c["path"], transparent_bg=False)
                print(f"screenshot -> {c['path']}")
            elif c["cmd"] == "toggle":
                ps.get_surface_mesh(c["name"]).set_enabled(bool(c["enabled"]))
            elif c["cmd"] == "set_view":
                ps.set_view_from_json(json.dumps(c["view"]))
            elif c["cmd"] == "save_view":
                views[c["name"]] = json.loads(ps.get_view_as_json())
                _save_views(part, views)
            elif c["cmd"] == "goto_view":
                ps.set_view_from_json(json.dumps(views[c["name"]]))
            elif c["cmd"] == "measure":
                for key in ("A", "B"):
                    if c.get(key) is not None:
                        ui[f"measure_{key}"] = np.asarray(c[key], dtype=float)
                _sync_measure_markers(ps, ui)
            elif c["cmd"] == "measure_clear":
                ui.pop("measure_A", None)
                ui.pop("measure_B", None)
                _sync_measure_markers(ps, ui)
        except Exception:
            traceback.print_exc()


def _handle_commands(ps, part: str, views: dict, ui: dict) -> None:
    """Drain the file inbox (see `_dispatch_commands` for the command
    shapes) and hand the parsed batch to the shared dispatcher."""
    if not CMD_FILE.exists():
        return
    try:
        cmds = json.loads(CMD_FILE.read_text())
    except Exception:
        traceback.print_exc()
        return
    finally:
        CMD_FILE.unlink(missing_ok=True)
    _dispatch_commands(ps, part, views, ui, cmds if isinstance(cmds, list) else [cmds])


def _views_ui(ps, psim, part: str, views: dict, ui: dict) -> None:
    """Bookmark panel in polyscope's command UI: save the current camera
    under a name, jump back with one click. Persisted per part."""
    psim.TextUnformatted("view bookmarks")
    changed, ui["name"] = psim.InputText("##bookmark_name", ui["name"])
    psim.SameLine()
    if psim.Button("save view"):
        nm = ui["name"].strip() or f"view {len(views) + 1}"
        views[nm] = json.loads(ps.get_view_as_json())
        _save_views(part, views)
        ui["name"] = ""
    dead = None
    for nm in views:
        if psim.Button(nm):
            ps.set_view_from_json(json.dumps(views[nm]))
        psim.SameLine()
        if psim.Button(f"x##{nm}"):
            dead = nm
    if dead:
        del views[dead]
        _save_views(part, views)


def _sync_measure_markers(ps, ui: dict) -> None:
    """Mirror the measure endpoints into marker structures: a red dot per
    captured point, plus the connecting segment once both ends exist."""
    pts = [p for p in (ui.get("measure_A"), ui.get("measure_B")) if p is not None]
    if pts:
        ps.register_point_cloud(
            "measure", np.array(pts), radius=0.004, color=(0.9, 0.15, 0.15))
    else:
        ps.remove_point_cloud("measure", error_if_absent=False)
    if len(pts) == 2:
        ps.register_curve_network(
            "measure:line", np.array(pts), np.array([[0, 1]]),
            radius=0.0012, color=(0.9, 0.15, 0.15))
    else:
        ps.remove_curve_network("measure:line", error_if_absent=False)


def _measure_ui(ps, psim, ui: dict) -> None:
    """Two-point ruler in the command UI: click a structure to pick (the
    hit point, not just the nearest vertex), press A/B to capture each
    end. Distance + axis deltas render here and in the state file."""
    psim.Separator()
    psim.TextUnformatted("measure")
    changed = False
    for key in ("A", "B"):
        if psim.Button(f"{key} = pick"):
            try:
                if ps.have_selection():
                    ui[f"measure_{key}"] = np.asarray(
                        ps.get_selection().position, dtype=float)
                    changed = True
            except Exception:
                traceback.print_exc()
        psim.SameLine()
        p = ui.get(f"measure_{key}")
        psim.TextUnformatted(
            "—" if p is None else f"({p[0]:.3f}, {p[1]:.3f}, {p[2]:.3f})")
    a, b = ui.get("measure_A"), ui.get("measure_B")
    if a is not None and b is not None:
        d = b - a
        psim.TextUnformatted(f"|AB| = {float(np.linalg.norm(d)):.3f} mm")
        psim.TextUnformatted(f"dxyz = ({d[0]:+.3f}, {d[1]:+.3f}, {d[2]:+.3f})")
    if (a is not None or b is not None) and psim.Button("clear##measure"):
        ui.pop("measure_A", None)
        ui.pop("measure_B", None)
        changed = True
    if changed:
        _sync_measure_markers(ps, ui)


def _anim_ui(ps, psim, state: dict) -> None:
    """Play/pause + the part's kinematic sliders. Every frame, re-pose the
    anim:* structures with the rigid 4x4s from the part's animation_frame()
    — pure matrix updates, no geometry rebuild, so it runs at render rate."""
    anim = state.get("anim")
    if anim is None:
        return
    psim.Separator()
    psim.TextUnformatted("animation")
    if psim.Button("pause" if anim["playing"] else "play"):
        anim["playing"] = not anim["playing"]
    for k, (lo, hi, _default) in anim["controls"].items():
        _, anim["values"][k] = psim.SliderFloat(k, anim["values"][k], lo, hi)
    now = time.time()
    dt = now - anim["t_prev"] if anim["playing"] else 0.0
    anim["t_prev"] = now
    tf = state["mod"].animation_frame(dt, anim["kin"], **anim["values"])
    for n, T in tf.items():
        try:
            ps.get_surface_mesh(f"anim:{n}").set_transform(
                np.asarray(T, dtype=float))
        except Exception:
            pass                      # structure hidden mid-swap — next frame


def watch(name: str, components=False, heatmap=False, diff=False, tol=0.1,
          overage=None, animate=False, steps_depth: int | None = None) -> int:
    """Open the window on parts.<name> and live-reload it on every save.

    Rebuilds run in a SUBPROCESS, not a thread: OCCT booleans and the
    heatmap proximity query hold the GIL, and sharing it with a 60fps
    render callback turns a 20s build into one that never finishes. A
    child process also gives crash isolation and true fresh-code reloads
    (cadlib edits included)."""
    import polyscope as ps

    from cadlib import registry

    mod = registry.load_part(name)
    if animate and steps_depth is None and not hasattr(mod, "animation"):
        print(f"part '{name}' has no animation() — nothing to animate")
        return 1
    try:
        from cadlib import focus
        focus.write(name)
    except Exception:
        pass
    watched = Path(mod.__file__).parent
    scene_file = STATE_DIR / f"polyview_scene_{os.getpid()}.pkl"

    def snapshot():
        return {f: f.stat().st_mtime for f in watched.rglob("*.py")}

    def start_worker() -> subprocess.Popen:
        cmd = [sys.executable, "-m", "cadlib.polyview", name,
               "--out", str(scene_file), "--tol", str(tol)]
        if components:
            cmd.append("--components")
        if heatmap:
            cmd.append("--heatmap")
        if diff:
            cmd.append("--diff")
        if overage is not None:
            cmd += ["--overage", str(overage)]
        if animate:
            cmd.append("--animate")
        if steps_depth is not None:
            cmd += ["--steps", "--depth", str(steps_depth)]
        return subprocess.Popen(cmd)

    ps.set_program_name(f"cad polyview — {name}")
    ps.set_up_dir("z_up")
    ps.set_navigation_style("turntable")     # orbit: z stays up, no trackball
    ps.set_ground_plane_mode("shadow_only")
    ps.init()
    ps.set_transparency_mode("pretty")

    import polyscope.imgui as psim

    t0 = time.time()                         # first build synchronously
    names = _apply_scene(ps, _build_scene(mod, components, heatmap, tol,
                                          diff=diff, overage=overage,
                                          animate=animate,
                                          steps_depth=steps_depth))
    print(f"built {name} in {time.time() - t0:.1f}s")

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        bus = Bus(SOCK_FILE)
    except BusBusy:
        print("bus: another polyview owns the socket — running without one")
        bus = None
    except OSError as exc:
        # The bus is additive: a directory sitting at the socket path, a
        # permissions problem, or any other OSError from Bus.__init__ must
        # never take the whole launch down with it.
        print(f"bus: {exc} — running without one")
        bus = None
    else:
        # A one-shot broadcast() here would reach nobody: clients only join
        # via poll()'s _accept(), and poll() first runs inside on_frame,
        # after ps.show() starts the loop below — Bus.clients is always
        # empty at this point. `greeting` is Bus's per-client answer: sent
        # the moment each client is actually accepted (see poll_worker for
        # the refresh after every rebuild).
        bus.greeting = {"event": "hello", "part": name, "names": names}

    views = _load_views(name)
    state = {"mtimes": snapshot(), "next_poll": 0.0, "names": names,
             "ui": {"name": ""}, "ui_error": False, "worker": None,
             "mod": mod, "anim": None, "last_sel": None}
    if animate and steps_depth is None:
        # `--steps --animate` composes the feature tree, not animation() --
        # `_build_scene` already ignores `animate` once `steps_depth` is
        # set (see its own guard), so installing `state["anim"]` here too
        # would leave `_anim_ui` calling `mod.animation_frame()` every
        # frame on a part that may not even define one.
        controls = (mod.animation_controls()
                    if hasattr(mod, "animation_controls") else {})
        state["anim"] = {
            "playing": True, "t_prev": time.time(), "controls": controls,
            "values": {k: c[2] for k, c in controls.items()}, "kin": {},
        }

    def poll_worker():
        w = state["worker"]
        if w is None:
            return
        rc = w.poll()
        if rc is None:
            return
        state["worker"] = None
        if rc == 0 and scene_file.exists():
            scene = pickle.loads(scene_file.read_bytes())
            scene_file.unlink(missing_ok=True)
            state["names"] = _apply_scene(ps, scene, state["names"])
            _sync_measure_markers(ps, state["ui"])   # survive remove_all
            if state["anim"] is not None:
                # kinematics run in THIS process — track the edited source
                state["mod"] = importlib.reload(state["mod"])
                controls = state["mod"].animation_controls()
                state["anim"]["controls"] = controls
                for k, c in controls.items():
                    state["anim"]["values"].setdefault(k, c[2])
            if bus is not None:
                bus.broadcast({"event": "scene", "part": name, "names": state["names"]})
                # keep the accept-time greeting in sync so a client that
                # connects AFTER this rebuild still gets the current names
                bus.greeting = {"event": "hello", "part": name, "names": state["names"]}
            print("scene refreshed")
        else:
            print(f"rebuild failed (exit {rc}) — keeping the previous scene")

    def on_frame():
        try:
            poll_worker()
            _views_ui(ps, psim, name, views, state["ui"])
            _measure_ui(ps, psim, state["ui"])
            _anim_ui(ps, psim, state)
        except Exception:
            if not state["ui_error"]:            # report once, keep running
                state["ui_error"] = True
                traceback.print_exc()

        if bus is not None:
            cmds = bus.poll()
            if cmds:
                _dispatch_commands(ps, name, views, state["ui"], cmds)

        sel = _read_selection(ps)
        sel_key = (sel["structure"], sel["index"]) if sel is not None else None
        if sel_key != state["last_sel"]:
            had_sel = state["last_sel"] is not None
            state["last_sel"] = sel_key
            if bus is not None:
                if sel is not None:
                    bus.broadcast({"event": "selection", **sel})
                elif had_sel:
                    # selected -> cleared: without this, `last_selection` on
                    # the nvim side (and anyone else's "current selection")
                    # is stale forever the moment polyscope's selection is
                    # cleared, since no event ever fires to say so.
                    bus.broadcast({"event": "selection", "structure": None})

        now = time.time()
        if now < state["next_poll"]:
            _handle_commands(ps, name, views, state["ui"])
            return
        state["next_poll"] = now + 0.5
        _handle_commands(ps, name, views, state["ui"])
        payload = _write_state(ps, name, state["names"], state["ui"])
        if bus is not None:
            bus.broadcast({"event": "state", **payload})
        cur = snapshot()
        if cur != state["mtimes"]:
            state["mtimes"] = cur
            if state["worker"] is None:
                print("change detected — rebuilding in subprocess…")
                state["worker"] = start_worker()

    ps.set_user_callback(on_frame)
    print("polyview open — save the part to refresh, close the window to exit")
    try:
        ps.show()
    finally:
        if bus is not None:
            bus.close()
    scene_file.unlink(missing_ok=True)
    return 0


def _worker_main(argv: list[str]) -> int:
    """`python -m cadlib.polyview <part> --out F [...]` — build + tessellate
    the scene in a fresh process and pickle it for the window to pick up."""
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--out", required=True)
    ap.add_argument("--tol", type=float, default=0.1)
    ap.add_argument("--components", action="store_true")
    ap.add_argument("--heatmap", action="store_true")
    ap.add_argument("--diff", action="store_true")
    ap.add_argument("--overage", type=float, default=None)
    ap.add_argument("--animate", action="store_true")
    ap.add_argument("--steps", action="store_true")
    ap.add_argument("--depth", type=int, default=1)
    a = ap.parse_args(argv)

    from cadlib import registry

    t0 = time.time()
    scene = _build_scene(registry.load_part(a.name), a.components, a.heatmap, a.tol,
                         diff=a.diff, overage=a.overage, animate=a.animate,
                         steps_depth=(a.depth if a.steps else None))
    Path(a.out).write_bytes(pickle.dumps(scene))
    print(f"rebuilt {a.name} in {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(_worker_main(sys.argv[1:]))
