"""`cad whatis` — point at a face in polyview, get told what should be there.

The select-a-face loop, first-class: reads the polyview state bridge
(~/.cache/cad/polyview_state.json), resolves the selected element on the
part's own tessellation, then reports everything the pipeline knows about
that spot — the nearest censused feature on the BUILT PART and on the
REFERENCE, full segment stacks side by side, and whether the point sits
inside a signed-diff site. The comparison line names the disagreement
("kit has an entry taper the part lacks") instead of leaving it to the
reader.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

STATE_FILE = Path.home() / ".cache" / "cad" / "polyview_state.json"


def _resolve_selection(mod, tol=0.1):
    state = json.loads(STATE_FILE.read_text())
    sel = state.get("selection")
    if not sel:
        raise ValueError("no selection in polyview — click a face first")
    # _to_arrays moved to cadlib.scene when the scene composer was extracted
    # out of polyview; whatis kept importing it from the old home.
    from .scene import _to_arrays

    V, F = _to_arrays(mod.build(), tol)
    idx = sel["index"]
    if idx < len(V):
        return state["part"], np.asarray(V[idx], dtype=float)
    return state["part"], np.asarray(V[F[idx - len(V)]].mean(axis=0), dtype=float)


def _nearest_feature(census, slots, point, max_d=5.0):
    best, bd = None, max_d
    for h in census:
        t = float((point - h.perp) @ h.axis)
        t_cl = min(max(t, h.t0), h.t1)
        d = float(np.linalg.norm(point - h.point(t_cl))) - h.bore_r
        if abs(d) < bd:
            best, bd = h, abs(d)
    for s in slots:
        t = float((point - s.perp) @ s.axis)
        t_cl = min(max(t, s.t0), s.t1)
        d = float(np.linalg.norm(point - s.point(t_cl))) - max(s.w, s.h) / 2
        if abs(d) < bd:
            best, bd = s, abs(d)
    return best, bd


def _describe(h) -> list[str]:
    from .holes import Hole

    if h is None:
        return ["  (nothing censused within 5mm)"]
    if isinstance(h, Hole):
        out = [f"  {h.kind} r={h.bore_r:.2f} axis {h.axis_name} {h.status} "
               f"t {h.t0:.2f} -> {h.t1:.2f} (depth {h.depth:.2f})"]
        for s in h.segments:
            if s["kind"] == "bore":
                out.append(f"    bore  r={s['r0']:.2f}  t {s['t0']:.2f} -> {s['t1']:.2f}")
            else:
                out.append(f"    taper r={s['r0']:.2f} -> {s['r1']:.2f}  "
                           f"t {s['t0']:.2f} -> {s['t1']:.2f}")
        return out
    return [f"  slot {h.shape} {h.w:.2f} x {h.h:.2f} corner_r={h.corner_r:.2f} "
            f"axis {h.axis_name} {h.status}"]


def run(part_name: str | None = None) -> str:
    from . import registry
    from .holes import census, load_target, slot_census

    if part_name is None:
        part_name = json.loads(STATE_FILE.read_text()).get("part")
    mod = registry.load_part(part_name)
    _, point = _resolve_selection(mod)
    lines = [f"{part_name}: selected face at "
             f"({point[0]:.2f}, {point[1]:.2f}, {point[2]:.2f})"]

    part_mesh = load_target(part_name)
    pc, ps = census(part_mesh), slot_census(part_mesh)
    ph, pd = _nearest_feature(pc, ps, point)
    lines.append(f"\non the PART (nearest feature, {pd:.2f}mm from surface):")
    lines += _describe(ph)

    refs = [r for r in getattr(mod, "REFERENCES", []) if r.lower().endswith(".stl")]
    kh = None
    if refs:
        kit = load_target(refs[0])
        kc, ks = census(kit), slot_census(kit)
        kh, kd = _nearest_feature(kc, ks, point)
        lines.append(f"\non the REFERENCE ({Path(refs[0]).name}):")
        lines += _describe(kh)

    from .holes import Hole

    if isinstance(ph, Hole) and isinstance(kh, Hole):
        verdicts = []
        p_tapers = sum(1 for s in ph.segments if s["kind"] == "taper")
        k_tapers = sum(1 for s in kh.segments if s["kind"] == "taper")
        p_bores = {round(s["r0"], 1) for s in ph.segments if s["kind"] == "bore"}
        k_bores = {round(s["r0"], 1) for s in kh.segments if s["kind"] == "bore"}
        if k_tapers > p_tapers:
            verdicts.append("reference has taper(s) — chamfer/countersink — the part lacks")
        if k_bores - p_bores:
            verdicts.append(f"reference has bore step(s) r{sorted(k_bores - p_bores)} the part lacks")
        if ph.status != kh.status:
            verdicts.append(f"status differs: part {ph.status}, reference {kh.status}")
        if abs(ph.depth - kh.depth) > 0.5:
            verdicts.append(f"depth differs: part {ph.depth:.2f}, reference {kh.depth:.2f}")
        lines.append("\nverdict: " + ("; ".join(verdicts) if verdicts
                                      else "stacks agree within tolerance"))
    return "\n".join(lines)
