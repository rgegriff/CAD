"""z-structure probes: deck levels and drafted-face drift.

The two hardest manual steps of the mk3s rehearsal, as commands:

`deck_report` — histogram planar top/bottom-facing face area by height.
A printed part's structure reads straight off it: base deck top, pad
tops, channel roofs, floor. These are the extrude heights of the model
the human is about to write.

`drift_report` — track axis-aligned outline edges across stations and
report linear offset drifts: "edge y=12.9 drifts -1.00 mm/mm over
z 0->4" IS a 45-degree printable flank, stated as a recipe. Catches
drafted channel walls and underside lips; non-axis-aligned drafted
faces are out of scope (v1).
"""

from __future__ import annotations

import numpy as np


def deck_levels(mesh, axis=(0, 0, 1.0), bin_w=0.15, min_frac=0.01):
    """[(z, area, facing)] planar levels, facing in {"up", "down"}."""
    from collections import defaultdict

    a = np.asarray(axis, dtype=float)
    a /= np.linalg.norm(a)
    ndot = mesh.face_normals @ a
    z = mesh.triangles_center @ a
    total = mesh.area_faces.sum()
    out = []
    for sign, facing in ((1, "up"), (-1, "down")):
        sel = ndot * sign > 0.999
        acc: dict = defaultdict(float)
        for k, ar in zip(np.round(z[sel] / bin_w).astype(int),
                         mesh.area_faces[sel]):
            acc[k] += ar
        for k, ar in acc.items():
            if ar >= min_frac * total:
                out.append((float(k * bin_w), float(ar), facing))
    out.sort()
    return out


def deck_report(mesh, axis=(0, 0, 1.0)) -> str:
    levels = deck_levels(mesh, axis)
    if not levels:
        return "no planar decks found"
    lines = ["deck levels (planar faces ⊥ axis, by area):"]
    for z, ar, facing in levels:
        bar = "#" * min(40, int(ar / 25) + 1)
        lines.append(f"  z={z:7.2f}  {facing:4s}  {ar:7.0f} mm2  {bar}")
    ups = sorted(((ar, z) for z, ar, f in levels if f == "up"), reverse=True)
    downs = [z for z, _, f in levels if f == "down"]
    if len(ups) >= 2:
        major = sorted(z for _, z in ups[:2])
        lines.append(f"deck structure: major decks z={major[0]:.2f} and "
                     f"z={major[1]:.2f}"
                     + (f"; underside levels at {sorted(set(downs))}" if len(downs) > 1 else ""))
    return "\n".join(lines)


def _station_edges(mesh, a, station, tol=0.1, min_len=2.0):
    """Axis-aligned line segments of the outline at one station:
    [(orient, offset, span_lo, span_hi)] with orient in {"u", "v"}."""
    from .fitting import fit_polyline

    sec = mesh.section(plane_origin=a * station, plane_normal=a)
    if sec is None:
        return []
    # basis consistent with profile.section_loops for named axes
    ax = np.abs(a)
    if ax[2] > 0.9:
        u, v = np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
    elif ax[1] > 0.9:
        u, v = np.array([1.0, 0, 0]), np.array([0, 0, 1.0])
    else:
        u, v = np.array([0, 1.0, 0]), np.array([0, 0, 1.0])
    edges = []
    for pts in sec.discrete:
        p = np.c_[pts @ u, pts @ v]
        for s in fit_polyline(p, tol=tol):
            if s[0] != "line":
                continue
            (x0, y0), (x1, y1) = s[1], s[2]
            if np.hypot(x1 - x0, y1 - y0) < min_len:
                continue
            if abs(y1 - y0) < 0.05:
                edges.append(("v", (y0 + y1) / 2, min(x0, x1), max(x0, x1)))
            elif abs(x1 - x0) < 0.05:
                edges.append(("u", (x0 + x1) / 2, min(y0, y1), max(y0, y1)))
    return edges


def drift_report(mesh, axis=(0, 0, 1.0), pitch=0.5, min_slope=0.2,
                 max_slope=3.0, min_run=4) -> str:
    """Chase axis-aligned outline edges across stations; report the ones
    whose offset drifts linearly — drafted faces, flanks, lips."""
    a = np.asarray(axis, dtype=float)
    a /= np.linalg.norm(a)
    tv = mesh.vertices @ a
    stations = np.arange(tv.min() + pitch / 2, tv.max(), pitch)
    chains: list[dict] = []
    active: list[dict] = []
    for st in stations:
        edges = _station_edges(mesh, a, st)
        nxt = []
        for orient, off, lo, hi in edges:
            best = None
            for c in active:
                if c["orient"] != orient:
                    continue
                doff = abs(off - c["offs"][-1])
                overlap = min(hi, c["hi"]) - max(lo, c["lo"])
                if doff <= max_slope * pitch + 0.1 and overlap > 1.0:
                    if best is None or doff < abs(off - best["offs"][-1]):
                        best = c
            if best is not None and best not in nxt:
                best["ts"].append(st)
                best["offs"].append(off)
                best["lo"], best["hi"] = lo, hi
                nxt.append(best)
            else:
                c = dict(orient=orient, ts=[st], offs=[off], lo=lo, hi=hi)
                chains.append(c)
                nxt.append(c)
        active = nxt
    lines = []
    for c in chains:
        if len(c["ts"]) < min_run:
            continue
        t = np.array(c["ts"])
        o = np.array(c["offs"])
        slope, icpt = np.polyfit(t, o, 1)
        resid = float(np.max(np.abs(np.polyval((slope, icpt), t) - o)))
        if abs(slope) < min_slope or abs(slope) > max_slope or resid > 0.3:
            continue
        ang = np.degrees(np.arctan(abs(slope)))
        lines.append(
            f"  {c['orient']}-edge at {o[0]:.2f} drifts {slope:+.2f} mm/mm "
            f"over t {t[0]:.2f} -> {t[-1]:.2f} ({ang:.0f} deg draft, "
            f"max dev {resid:.2f})"
        )
    if not lines:
        return "no drafted axis-aligned faces found"
    return "drafted faces (edge drift across stations):\n" + "\n".join(sorted(set(lines)))
