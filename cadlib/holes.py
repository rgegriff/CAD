"""`cad holes` — cylindrical-feature census of a mesh.

Sweeps section planes along each candidate axis, fits circles to the section
loops (cadlib.fitting), chains matching circles across consecutive sections
into runs, and reports every hole: radius, depth, counterbore/chamfer steps,
and — the reason this exists — whether the hole is BLIND or THROUGH, decided
by a containment test just past each end. Output doubles as paste-ready
Python so hole tables get generated instead of hand-transcribed.

Axis-aligned only (±X/±Y/±Z plus any --axis you pass, e.g. a fan normal);
no free cylinder hunting. For printed parts that covers nearly everything.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .fitting import fit_circle

AXES_DEFAULT = {"X": (1.0, 0.0, 0.0), "Y": (0.0, 1.0, 0.0), "Z": (0.0, 0.0, 1.0)}
# which two world coordinates to print as a hole's cross position, per axis
_UV = {"X": ("y", 1, "z", 2), "Y": ("x", 0, "z", 2), "Z": ("x", 0, "y", 1)}


def heal(mesh):
    """Watertight-or-bust: manifold self-union heals downloaded STLs."""
    import trimesh

    if mesh.is_watertight:
        return mesh
    fixed = trimesh.boolean.union([mesh, mesh], engine="manifold",
                                  check_volume=False)
    if len(fixed.faces) == 0:
        # manifold "healed" a badly-open mesh down to nothing once and
        # every downstream tool quietly measured the void
        raise ValueError(
            "heal: self-union returned an EMPTY mesh — source has open "
            "seams beyond repair; fix the geometry, don't measure nothing")
    return fixed


def load_target(target: str, center: str | bool = "xy", tess: float = 0.02):
    """A trimesh from an STL/STEP path or a part name (built + tessellated)."""
    from .meshops import _cq_as_trimesh, _stl_as_trimesh

    p = Path(target)
    if p.suffix.lower() in (".step", ".stp"):
        from .reference import load_reference

        return heal(_cq_as_trimesh(load_reference(target, center=center), tess))
    if p.suffix.lower() == ".stl" or p.exists():
        return heal(_stl_as_trimesh(target, center=center))
    from . import registry

    return heal(_cq_as_trimesh(registry.load_part(target).build(), tess))


@dataclass(eq=False)
class Hole:
    axis_name: str
    axis: np.ndarray
    perp: np.ndarray                  # foot of the hole axis (t = 0 point)
    samples: list = field(default_factory=list)   # [(t, r)] sorted by t
    segments: list = field(default_factory=list)  # dicts: kind, r0, r1, t0, t1
    status: str = "?"
    ends: dict = field(default_factory=dict)      # t -> {"air": bool, "next": float|None}
    kind: str = "hole"                # "hole" | "bore" (large: pilots, pockets)

    @property
    def t0(self):
        return self.samples[0][0]

    @property
    def t1(self):
        return self.samples[-1][0]

    @property
    def depth(self):
        return self.t1 - self.t0

    @property
    def bore_r(self):
        bores = [s for s in self.segments if s["kind"] == "bore"]
        if bores:
            return max(bores, key=lambda s: s["t1"] - s["t0"])["r0"]
        return float(np.median([r for _, r in self.samples]))

    def point(self, t):
        return self.perp + self.axis * t


def _collect_circles(mesh, axis, pitch, fit_tol, r_max, min_pts):
    """(t, r, center3, perp3) for every circular loop in the sweep."""
    a = np.asarray(axis, dtype=float)
    a /= np.linalg.norm(a)
    tv = mesh.vertices @ a
    heights = np.arange(0.0, tv.max() - tv.min(), pitch)
    sections = mesh.section_multiplane(
        plane_origin=a * tv.min(), plane_normal=a, heights=heights
    )
    out = []
    for sec in sections:
        if sec is None:
            continue
        M = np.asarray(sec.metadata["to_3D"])
        for loop in sec.discrete:
            if len(loop) < min_pts + 1:
                continue
            cx, cy, r, err = fit_circle(loop[:-1])
            if err > fit_tol or r > r_max or r < 0.3:
                continue
            c3 = (M @ np.array([cx, cy, 0.0, 1.0]))[:3]
            t = float(c3 @ a)
            out.append((t, float(r), c3, c3 - t * a))
    out.sort(key=lambda x: x[0])
    return a, out


def _chain_runs(a, circles, axis_name, pitch, perp_tol=0.15, r_step=0.15):
    """Chain circles into runs: same cross-axis position, continuous radius."""
    runs: list[Hole] = []
    active: list[Hole] = []
    for t, r, _c3, perp in circles:
        active = [h for h in active if t - h.t1 <= 2.5 * pitch]
        hit = None
        for h in active:
            if (np.linalg.norm(h.perp - perp) < perp_tol
                    and abs(h.samples[-1][1] - r) < r_step):
                hit = h
                break
        if hit is None:
            hit = Hole(axis_name=axis_name, axis=a, perp=perp)
            runs.append(hit)
            active.append(hit)
        hit.samples.append((t, r))
    return [h for h in runs if len(h.samples) >= 3]


def _merge_coaxial(runs, pitch, mesh=None, perp_tol=0.2, gap_max=4.0):
    """Merge coaxial runs into one drilled stack. A counterbore step splits
    the chain (radius jump), and cone/step transitions on faceted meshes
    drop whole spans of sections — so beyond the small always-merge gap,
    two coaxial runs merge whenever the axis midpoint between them is AIR:
    one continuous air column is one hole, no magic gap constant."""
    runs = sorted(runs, key=lambda h: h.t0)
    merged: list[Hole] = []
    for h in runs:
        for m in merged:
            if np.linalg.norm(m.perp - h.perp) >= perp_tol:
                continue
            gap = h.t0 - m.t1
            join = gap <= 2.5 * pitch
            if not join and gap <= gap_max and mesh is not None:
                mid = h.point((m.t1 + h.t0) / 2)
                join = not bool(mesh.contains(mid[None])[0])
            if join:
                m.samples.extend(h.samples)
                m.samples.sort(key=lambda s: s[0])
                break
        else:
            merged.append(h)
    return merged


def _segment_radius(h: Hole, tol=0.045):
    """Split a run's (t, r) profile into bore plateaus and tapered spans."""
    ts = np.array([t for t, _ in h.samples])
    rs = np.array([r for _, r in h.samples])
    # greedy plateau split
    raw = []
    i, n = 0, len(rs)
    while i < n:
        j = i
        while j + 1 < n and abs(rs[j + 1] - np.median(rs[i : j + 2])) <= tol:
            j += 1
        raw.append((i, j))
        i = j + 1
    # merge consecutive short fragments into tapers (chamfer/csk cones
    # fragment under the plateau rule; their radii drift monotonically)
    segs = []
    k = 0
    while k < len(raw):
        i0, i1 = raw[k]
        if i1 - i0 + 1 >= 3:
            segs.append((i0, i1, "bore"))
            k += 1
            continue
        j = k
        while j + 1 < len(raw) and raw[j + 1][1] - raw[j + 1][0] + 1 < 3:
            j += 1
        segs.append((raw[k][0], raw[j][1], "taper"))
        k = j + 1
    h.segments = []
    for i0, i1, kind in segs:
        seg_r = rs[i0 : i1 + 1]
        if kind == "bore" and seg_r.max() - seg_r.min() > 2 * tol:
            kind = "taper"
        h.segments.append(dict(
            kind=kind, t0=float(ts[i0]), t1=float(ts[i1]),
            r0=float(np.median(seg_r) if kind == "bore" else seg_r[0]),
            r1=float(np.median(seg_r) if kind == "bore" else seg_r[-1]),
        ))


def census(mesh, axes: dict | None = None, pitch=0.1, fit_tol=0.06,
           r_max=6.5, bore_max=28.0, min_pts=8) -> list[Hole]:
    """Cylindrical census. Circles up to r_max are insert-class "holes";
    r_max..bore_max are "bores" (motor pilots, bearing pockets, big
    openings) — same chaining, reported as their own class so a O16 motor
    bore can never again hide behind an insert-hole radius cap."""
    axes = axes or AXES_DEFAULT
    holes: list[Hole] = []
    for name, axis in axes.items():
        a, circles = _collect_circles(mesh, axis, pitch, fit_tol, bore_max, min_pts)
        runs = _chain_runs(a, circles, name, pitch)
        if not runs:
            continue
        # drop bosses: a hole's center is air, a pin/boss center is material
        mids = np.array([h.point((h.t0 + h.t1) / 2) for h in runs])
        keep = mesh.contains(mids)
        runs = [h for h, solid in zip(runs, keep) if not solid]
        runs = _merge_coaxial(runs, pitch, mesh=mesh)
        for h in runs:
            _segment_radius(h)
            if h.bore_r > r_max:
                h.kind = "bore"
        holes.extend(runs)

    if not holes:
        return holes
    # blind vs through: parity just past each end
    delta = 0.2
    probes = []
    for h in holes:
        probes += [h.point(h.t0 - delta), h.point(h.t1 + delta)]
    solid = mesh.contains(np.array(probes))
    for i, h in enumerate(holes):
        lo_solid, hi_solid = bool(solid[2 * i]), bool(solid[2 * i + 1])
        h.ends = {"lo": {"air": not lo_solid}, "hi": {"air": not hi_solid}}
        n_air = (not lo_solid) + (not hi_solid)
        h.status = ("THROUGH", "BLIND", "INTERNAL")[2 - n_air]
    # what lies beyond each open end
    origins, dirs, owners = [], [], []
    for h in holes:
        for key, tt, sgn in (("lo", h.t0, -1.0), ("hi", h.t1, 1.0)):
            if h.ends[key]["air"]:
                origins.append(h.point(tt + sgn * delta))
                dirs.append(h.axis * sgn)
                owners.append((h, key))
    if origins:
        locs, idx_ray, _ = mesh.ray.intersects_location(
            np.array(origins), np.array(dirs), multiple_hits=False
        )
        nxt = {}
        for loc, ir in zip(locs, idx_ray):
            nxt[ir] = float(np.linalg.norm(loc - origins[ir]))
        for ir, (h, key) in enumerate(owners):
            h.ends[key]["next"] = nxt.get(ir)
    return holes


def compare(ours: list[Hole], theirs: list[Hole], perp_tol=0.5, r_tol=0.2):
    """Match two censuses hole-by-hole and diff what matters: status
    (BLIND vs THROUGH) and depth. Returns (mismatches, only_ours,
    only_theirs) where a mismatch is (hole_a, hole_b, [reasons])."""
    unmatched = list(theirs)
    mismatches, only_ours = [], []
    for a in ours:
        best = None
        for b in unmatched:
            if (a.axis_name == b.axis_name
                    and np.linalg.norm(a.perp - b.perp) < perp_tol
                    and abs(a.bore_r - b.bore_r) < r_tol
                    and not (a.t1 < b.t0 - 1.0 or b.t1 < a.t0 - 1.0)):
                best = b
                break
        if best is None:
            only_ours.append(a)
            continue
        unmatched.remove(best)
        reasons = []
        if a.status != best.status:
            reasons.append(f"status {a.status} vs {best.status}")
        if abs(a.depth - best.depth) > 0.5:
            reasons.append(f"depth {a.depth:.2f} vs {best.depth:.2f}")
        if reasons:
            mismatches.append((a, best, reasons))
    return mismatches, only_ours, unmatched


def report_compare(ours, theirs, labels=("A", "B")) -> str:
    mism, only_a, only_b = compare(ours, theirs)
    la, lb = labels
    lines = [f"hole census: {la}={len(ours)} holes, {lb}={len(theirs)} holes"]
    if not (mism or only_a or only_b):
        lines.append("all holes match.")
        return "\n".join(lines)
    if mism:
        lines.append(f"-- {len(mism)} mismatches --")
        for a, b, reasons in mism:
            lines.append(f"  {a.axis_name}  {_fmt_pos(a)}  r={a.bore_r:.2f}: "
                         + "; ".join(reasons))
    for label, hs in ((la, only_a), (lb, only_b)):
        if hs:
            lines.append(f"-- only in {label}: {len(hs)} --")
            for h in hs:
                lines.append(f"  {h.axis_name}  {_fmt_pos(h)}  r={h.bore_r:.2f}  "
                             f"{h.status} depth {h.depth:.2f}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# reporting
# ---------------------------------------------------------------------------

def _fmt_pos(h: Hole):
    if h.axis_name in _UV:
        ul, ui, vl, vi = _UV[h.axis_name]
        return f"{ul}={h.perp[ui]:.2f} {vl}={h.perp[vi]:.2f}"
    p = h.perp
    return f"perp=({p[0]:.2f},{p[1]:.2f},{p[2]:.2f})"


def report(holes: list[Hole], as_python=True) -> str:
    lines = []
    by_axis: dict[str, list[Hole]] = {}
    for h in holes:
        by_axis.setdefault(h.axis_name, []).append(h)
    for name in sorted(by_axis):
        axis_holes = sorted(by_axis[name], key=lambda h: (round(h.bore_r, 1), *h.perp))
        al = name.lower() if name in _UV else "t"
        lines.append(f"== axis {name} ==  ({len(axis_holes)} holes)")
        for h in axis_holes:
            lines.append(
                f"  {h.status:7s} r={h.bore_r:.2f}  {_fmt_pos(h)}  "
                f"{al} {h.t0:.2f} -> {h.t1:.2f}  depth {h.depth:.2f}"
            )
            for s in h.segments:
                if s["kind"] == "bore":
                    lines.append(f"      bore  r={s['r0']:.2f}   {al} {s['t0']:.2f} -> {s['t1']:.2f}")
                else:
                    lines.append(
                        f"      taper r={s['r0']:.2f} -> {s['r1']:.2f}  "
                        f"{al} {s['t0']:.2f} -> {s['t1']:.2f}"
                    )
            for key, tt in (("lo", h.t0), ("hi", h.t1)):
                e = h.ends.get(key, {})
                if e.get("air"):
                    nx = e.get("next")
                    beyond = f"next surface {nx:.2f}mm on" if nx else "open to exterior"
                    lines.append(f"      end {al}={tt:.2f}: air, {beyond}")
        lines.append("")
    if as_python and holes:
        lines.append("# paste-ready: (axis, u, v, bore_r, t0, t1, status)")
        lines.append("HOLES = [")
        for name in sorted(by_axis):
            for h in sorted(by_axis[name], key=lambda h: tuple(h.perp)):
                if h.axis_name in _UV:
                    _, ui, _, vi = _UV[h.axis_name]
                    u, v = h.perp[ui], h.perp[vi]
                else:
                    u, v = h.perp[0], h.perp[1]
                lines.append(
                    f'    ("{name}", {u:.3f}, {v:.3f}, {h.bore_r:.2f}, '
                    f'{h.t0:.2f}, {h.t1:.2f}, "{h.status}"),'
                )
        lines.append("]")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# slot census — obround/roundrect windows the circle sweep can't see
# ---------------------------------------------------------------------------

@dataclass(eq=False)
class Slot:
    axis_name: str
    axis: np.ndarray
    perp: np.ndarray                  # foot of the slot's own axis
    w: float = 0.0                    # in-section extents (u, v order)
    h: float = 0.0
    corner_r: float = 0.0
    shape: str = "roundrect"
    samples: list = field(default_factory=list)   # [t]
    status: str = "?"
    ends: dict = field(default_factory=dict)

    @property
    def t0(self):
        return self.samples[0]

    @property
    def t1(self):
        return self.samples[-1]

    @property
    def depth(self):
        return self.t1 - self.t0

    def point(self, t):
        return self.perp + self.axis * t


def slot_census(mesh, axes: dict | None = None, pitch=0.2, min_dim=1.0,
                max_dim=25.0, min_pts=8) -> list[Slot]:
    """Sweep for obround/roundrect loops and chain them like holes.

    A slot is a non-circular closed loop with stable dims across stations
    and air at its center. The mk3s vertical slot (2.5 x 6.5) — invisible
    to the circle census — is the acceptance case."""
    from .fitting import classify_loop

    axes = axes or AXES_DEFAULT
    out: list[Slot] = []
    for name, axis in axes.items():
        a = np.asarray(axis, dtype=float)
        a /= np.linalg.norm(a)
        tv = mesh.vertices @ a
        heights = np.arange(0.0, tv.max() - tv.min(), pitch)
        sections = mesh.section_multiplane(
            plane_origin=a * tv.min(), plane_normal=a, heights=heights)
        found = []
        for sec in sections:
            if sec is None:
                continue
            M = np.asarray(sec.metadata["to_3D"])
            for loop in sec.discrete:
                if len(loop) < min_pts + 1:
                    continue
                shape, prm = classify_loop(loop[:-1], circle_err=0.12)
                if shape == "circle":
                    continue
                w, h = prm["w"], prm["h"]
                if not (min_dim <= min(w, h) and max(w, h) <= max_dim):
                    continue
                c3 = (M @ np.array([prm["cx"], prm["cy"], 0.0, 1.0]))[:3]
                t = float(c3 @ a)
                found.append((t, shape, prm, c3 - t * a))
        found.sort(key=lambda x: x[0])
        # chain by foot position + stable dims
        runs: list[Slot] = []
        active: list[Slot] = []
        for t, shape, prm, perp in found:
            active = [s for s in active if t - s.t1 <= 2.5 * pitch]
            hit = None
            for s in active:
                if (np.linalg.norm(s.perp - perp) < 0.4
                        and abs(s.w - prm["w"]) < 0.4
                        and abs(s.h - prm["h"]) < 0.4):
                    hit = s
                    break
            if hit is None:
                hit = Slot(axis_name=name, axis=a, perp=perp,
                           w=prm["w"], h=prm["h"],
                           corner_r=prm["corner_r"], shape=shape)
                runs.append(hit)
                active.append(hit)
            hit.samples.append(t)
        # a slot is a PRISM: its depth must be commensurate with its
        # cross-section, or it's just a fragment of some larger carved
        # feature's cross-cut (bores and channels shed these constantly)
        runs = [s for s in runs
                if len(s.samples) >= 3
                and s.depth >= max(1.5, 0.3 * min(s.w, s.h))]
        if not runs:
            continue
        # slots enclose air; drop solid-centered boss rings
        mids = np.array([s.point((s.t0 + s.t1) / 2) for s in runs])
        keep = mesh.contains(mids)
        runs = [s for s, solid in zip(runs, keep) if not solid]
        # blind vs through, like holes
        delta = 0.2
        if runs:
            probes = []
            for s in runs:
                probes += [s.point(s.t0 - delta), s.point(s.t1 + delta)]
            solid = mesh.contains(np.array(probes))
            for i, s in enumerate(runs):
                lo_s, hi_s = bool(solid[2 * i]), bool(solid[2 * i + 1])
                s.ends = {"lo": {"air": not lo_s}, "hi": {"air": not hi_s}}
                n_air = (not lo_s) + (not hi_s)
                s.status = ("THROUGH", "BLIND", "INTERNAL")[2 - n_air]
        out.extend(runs)
    return out


def report_slots(slots: list[Slot]) -> str:
    if not slots:
        return ""
    lines = [f"== slots/windows ==  ({len(slots)})"]
    for s in sorted(slots, key=lambda s: (s.axis_name, *s.perp)):
        if s.axis_name in _UV:
            ul, ui, vl, vi = _UV[s.axis_name]
            pos = f"{ul}={s.perp[ui]:.2f} {vl}={s.perp[vi]:.2f}"
        else:
            pos = f"perp=({s.perp[0]:.2f},{s.perp[1]:.2f},{s.perp[2]:.2f})"
        lines.append(
            f"  {s.status:7s} {s.shape} {s.w:.2f} x {s.h:.2f} "
            f"corner_r={s.corner_r:.2f}  {pos}  "
            f"t {s.t0:.2f} -> {s.t1:.2f}  depth {s.depth:.2f}"
        )
    return "\n".join(lines)
