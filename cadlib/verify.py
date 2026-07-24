"""`cad verify` — executable interface specs (S4 of the remodel pipeline).

A part module may ship an `interfaces.py` next to it declaring what the
part must DO, as a `CHECKS` list of the dataclasses below. `cad verify`
builds the part and tests every claim, so "the top cap wouldn't mount"
becomes a red line before anything is printed:

    HoleReq   — a hole exists at a place, with a radius, a status
                (THROUGH/BLIND) and a minimum depth. Verified against a
                cad-holes census of the built part.
    ReachReq  — a straight tool (screwdriver, hex key, screw shaft) of
                given radius must pass through clear air along an axis.
                Encodes access: wells, screw paths, probe drops.
    ClearReq  — a posed partner mesh must not intersect the part beyond
                max_overlap mm3. Poses are the modeler's declaration.

Purpose statements that can be executable should live here; the prose
'why' belongs in features.md alongside (S3).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class HoleReq:
    at: tuple                  # a point on the hole axis, near the entry
    axis: tuple                # hole axis direction (either sign)
    r: float
    status: str = "THROUGH"    # THROUGH | BLIND
    min_depth: float = 0.0
    label: str = ""


@dataclass
class ReachReq:
    start: tuple               # tool tip entry point (in air)
    axis: tuple
    r: float
    length: float
    label: str = ""
    max_graze: float = 0.05    # mm3 of tool/part overlap tolerated


@dataclass
class ClearReq:
    partner: str               # STL/STEP path
    transform: tuple = ()      # 4x4 row-major pose of partner in part frame
    max_overlap: float = 0.05  # mm3
    center: str | bool = False # centering applied to the partner on load
    label: str = ""


@dataclass
class Result:
    ok: bool
    text: str


def _check_holes(mesh, reqs: list[HoleReq]) -> list[Result]:
    from . import holes as H

    axes: dict[str, np.ndarray] = {}
    for q in reqs:
        a = np.asarray(q.axis, dtype=float)
        a /= np.linalg.norm(a)
        key = "XYZ"[int(np.argmax(np.abs(a)))] if np.max(np.abs(a)) > 0.99 \
            else f"A({a[0]:.2f},{a[1]:.2f},{a[2]:.2f})"
        axes.setdefault(key, np.abs(a) if key in "XYZ" else a)
    census = H.census(mesh, axes)
    out = []
    for q in reqs:
        a = np.asarray(q.axis, dtype=float)
        a /= np.linalg.norm(a)
        p = np.asarray(q.at, dtype=float)
        foot = p - (p @ a) * a
        best, bd = None, 1e9
        for h in census:
            if abs(abs(h.axis @ a) - 1) > 0.01:
                continue
            d = np.linalg.norm(h.perp - foot)
            if d < 0.6 and d < bd and abs(h.bore_r - q.r) < 0.25:
                best, bd = h, d
        name = q.label or f"hole r{q.r} at {tuple(round(v, 2) for v in q.at)}"
        if best is None:
            out.append(Result(False, f"{name}: NOT FOUND"))
        elif best.status != q.status:
            out.append(Result(False, f"{name}: {best.status}, expected {q.status} "
                                     f"(depth {best.depth:.2f})"))
        elif best.depth + 0.25 < q.min_depth:
            out.append(Result(False, f"{name}: depth {best.depth:.2f} < {q.min_depth}"))
        else:
            out.append(Result(True, f"{name}: {best.status} depth {best.depth:.2f}"))
    return out


def _check_reach(mesh, q: ReachReq) -> Result:
    import trimesh

    a = np.asarray(q.axis, dtype=float)
    a /= np.linalg.norm(a)
    T = trimesh.geometry.align_vectors([0, 0, 1], a)
    T[:3, 3] = np.asarray(q.start) + a * q.length / 2
    tool = trimesh.creation.cylinder(radius=q.r, height=q.length, transform=T)
    hit = trimesh.boolean.intersection([mesh, tool], engine="manifold",
                                       check_volume=False)
    vol = float(abs(hit.volume)) if len(hit.faces) else 0.0
    name = q.label or f"reach r{q.r} x{q.length}"
    if vol > q.max_graze:
        c = hit.centroid if len(hit.faces) else (0, 0, 0)
        return Result(False, f"{name}: tool hits {vol:.2f} mm3 of material "
                             f"near ({c[0]:.1f},{c[1]:.1f},{c[2]:.1f})")
    return Result(True, f"{name}: clear")


def _check_clear(mesh, q: ClearReq) -> Result:
    import trimesh

    from .holes import load_target

    partner = load_target(q.partner, center=q.center)
    if q.transform:
        partner.apply_transform(np.asarray(q.transform, dtype=float).reshape(4, 4))
    hit = trimesh.boolean.intersection([mesh, partner], engine="manifold",
                                       check_volume=False)
    vol = float(abs(hit.volume)) if len(hit.faces) else 0.0
    name = q.label or f"clearance vs {q.partner}"
    if vol > q.max_overlap:
        c = hit.centroid
        return Result(False, f"{name}: overlaps {vol:.2f} mm3 "
                             f"near ({c[0]:.1f},{c[1]:.1f},{c[2]:.1f})")
    return Result(True, f"{name}: clear ({vol:.2f} mm3)")


def run(name: str) -> tuple[str, bool]:
    import importlib

    from .holes import load_target

    spec = importlib.import_module(f"parts.{name}.interfaces")
    checks = spec.CHECKS
    mesh = load_target(name)
    results: list[Result] = []
    results += _check_holes(mesh, [q for q in checks if isinstance(q, HoleReq)])
    for q in checks:
        if isinstance(q, ReachReq):
            results.append(_check_reach(mesh, q))
        elif isinstance(q, ClearReq):
            results.append(_check_clear(mesh, q))
    lines = []
    for r in results:
        lines.append(("  + " if r.ok else "  X ") + r.text)
    passed = sum(r.ok for r in results)
    ok = passed == len(results)
    lines.append(f"\n{passed}/{len(results)} checks passed")
    return "\n".join(lines), ok
