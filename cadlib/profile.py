"""`cad profile` — section any mesh into a line/arc recipe, optionally as
paste-ready CadQuery construction tables.

This is the probe that was reimplemented inline four times during the
mk3s_motor_plate dress rehearsal, promoted and hardened. One command:

    cad profile <stl|part> z 5.5            # human recipe per loop
    cad profile <stl|part> z 5.5 --cq       # ("L",x,y)/("A",mx,my,x,y) tables

The --cq tables replay through a _path()-style builder (see the scaffold
template): moveTo(start), lineTo / threePointArc per row, close. Every
emitted wire is pre-flighted through OCCT right here — a recipe that
won't build a valid closed wire is reported, not discovered later as a
cryptic invalid-solid assertion in build().
"""

from __future__ import annotations

import numpy as np

from .fitting import describe_segments, fit_polyline

_AXES = {"x": (1.0, 0, 0), "y": (0, 1.0, 0), "z": (0, 0, 1.0)}
# (u, v) world bases per axis, matching cad holes' _UV convention
_BASES = {
    "x": ((0, 1.0, 0), (0, 0, 1.0)),
    "y": ((1.0, 0, 0), (0, 0, 1.0)),
    "z": ((1.0, 0, 0), (0, 1.0, 0)),
}


def section_loops(mesh, axis: str | tuple, station: float):
    """Closed loops of a planar section, as (n, 2) arrays in (u, v).

    axis: "x"/"y"/"z" or a custom (nx, ny, nz); custom axes use the
    cavity-style basis (u = up-hint x n)."""
    if isinstance(axis, str):
        n = np.asarray(_AXES[axis], dtype=float)
        u, v = (np.asarray(b, dtype=float) for b in _BASES[axis])
    else:
        from .views import _plane_basis

        n, u, v = _plane_basis(axis)
    sec = mesh.section(plane_origin=n * station, plane_normal=n)
    if sec is None:
        return [], n, u, v
    loops = []
    for pts in sec.discrete:
        loops.append(np.c_[pts @ u, pts @ v])
    loops.sort(key=lambda p: -_area(p))
    return loops, n, u, v


def _area(p):
    return 0.5 * abs(np.sum(p[:-1, 0] * p[1:, 1] - p[1:, 0] * p[:-1, 1]))


def format_cq(segs, name: str, per_line: int = 3) -> str:
    """A recipe as paste-ready python: START tuple + ("L"/"A", ...) rows."""
    start = segs[0][1]
    rows = []
    for s in segs:
        if s[0] == "line":
            rows.append(f'("L", {s[2][0]:.2f}, {s[2][1]:.2f})')
        else:
            rows.append(f'("A", {s[2][0]:.2f}, {s[2][1]:.2f}, '
                        f"{s[3][0]:.2f}, {s[3][1]:.2f})")
    out = [f"{name}_START = ({start[0]:.2f}, {start[1]:.2f})", f"{name} = ["]
    for i in range(0, len(rows), per_line):
        out.append("    " + ", ".join(rows[i : i + per_line]) + ",")
    out.append("]")
    return "\n".join(out)


def preflight(segs) -> str:
    """Build the recipe as an OCCT wire and report, instead of letting a
    bad arc surface later as an invalid solid."""
    try:
        import cadquery as cq

        wp = cq.Workplane("XY").moveTo(*segs[0][1])
        for s in segs:
            if s[0] == "line":
                wp = wp.lineTo(*s[2])
            else:
                wp = wp.threePointArc(tuple(s[2]), tuple(s[3]))
        wire = wp.close().wire().val()
        face = cq.Face.makeFromWires(wire)
        if not face.isValid():
            return "wire closes but face is INVALID (self-intersection?)"
        return f"wire OK (area {face.Area():.1f} mm2)"
    except Exception as e:
        return f"FAILED to build: {type(e).__name__}: {e}"


def run(target: str, axis: str, station: float, cq_out: bool = False,
        tol: float = 0.08, min_area: float = 5.0, center="xy") -> str:
    from .holes import load_target

    if "," in axis:
        ax: str | tuple = tuple(float(t) for t in axis.split(","))
        ax_label = "custom"
    else:
        ax, ax_label = axis.lower(), axis.lower()
    mesh = load_target(target, center=center)
    loops, n, u, v = section_loops(mesh, ax, station)
    lines = [f"{target} — section {ax_label}={station} "
             f"({len(loops)} loops, tol {tol})"]
    idx = 0
    for p in loops:
        a = _area(p)
        if a < min_area:
            continue
        segs = fit_polyline(p, tol=tol)
        n_arc = sum(1 for s in segs if s[0] == "arc")
        name = f"LOOP{idx}"
        lines.append(f"\n# {name}: area {a:.0f} mm2, {len(p)} pts -> "
                     f"{len(segs) - n_arc} lines + {n_arc} arcs — {preflight(segs)}")
        # slotted-open bores never close a loop for the census, but their
        # arcs are right here — claim them
        from . import standards

        for s_ in segs:
            if s_[0] == "arc" and s_[5] >= 3.0 and abs(s_[6]) >= 60:
                for c in standards.classify_bore(s_[5]):
                    if c.confidence >= 0.4:
                        lines.append(f"#   arc r={s_[5]:.2f} about "
                                     f"({s_[4][0]:.2f}, {s_[4][1]:.2f}) "
                                     f"~ maybe {c}")
        if cq_out:
            lines.append(format_cq(segs, name))
        else:
            lines += ["  " + t for t in describe_segments(segs)]
        idx += 1
    if idx == 0:
        lines.append("no loops above --min-area")
    return "\n".join(lines)
