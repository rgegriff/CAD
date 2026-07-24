"""Pattern detection over a hole census (S2 of the remodel pipeline).

Raw holes are facts; patterns are the first rung of design intent. A human
reading a part sees "4x M3 on a 32mm square" and "3 side bores, mirrored" —
not fourteen independent cylinders. This module groups a census the same
way: mirror pairs across x=0, axis-aligned rectangles, evenly spaced lines.
The groups drive scaffold Params naming and de-duplicate view annotations.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .holes import _UV, Hole


@dataclass
class Group:
    kind: str                 # "rect" | "line" | "mirror_pair" | "single"
    holes: list[Hole] = field(default_factory=list)
    note: str = ""

    @property
    def r(self):
        return float(np.median([h.bore_r for h in self.holes]))


def _uv(h: Hole):
    if h.axis_name in _UV:
        _, ui, _, vi = _UV[h.axis_name]
        return np.array([h.perp[ui], h.perp[vi]])
    # custom axis: project onto the face plane's own basis — raw world
    # coords foreshorten spacings by cos(tilt) and break pattern matching
    from .views import _plane_basis

    _, u, v = _plane_basis(h.axis)
    return np.array([float(h.perp @ u), float(h.perp @ v)])


def _find_rects(holes, tol=0.3):
    """Axis-aligned rectangles: 4 holes sharing two |u| and two |v| values."""
    rects = []
    used = set()
    pts = [(_uv(h), h) for h in holes]
    for i, (p, h) in enumerate(pts):
        if id(h) in used:
            continue
        quad = [x for x in pts if id(x[1]) not in used
                and abs(abs(x[0][0]) - abs(p[0])) < tol
                and abs(abs(x[0][1]) - abs(p[1])) < tol]
        signs = {(np.sign(x[0][0]), np.sign(x[0][1])) for x in quad}
        if len(quad) == 4 and len(signs) == 4:
            for x in quad:
                used.add(id(x[1]))
            w, hgt = 2 * abs(p[0]), 2 * abs(p[1])
            rects.append(Group("rect", [x[1] for x in quad],
                               note=f"{w:.2f} x {hgt:.2f} pattern"))
    return rects, [h for h in holes if id(h) not in used]


def _find_lines(holes, tol=0.3):
    """3+ holes sharing one coordinate, evenly spaced along the other."""
    lines = []
    used = set()
    for ci, cj in ((0, 1), (1, 0)):
        for h in holes:
            if id(h) in used:
                continue
            p = _uv(h)
            run = [x for x in holes if id(x) not in used
                   and abs(_uv(x)[ci] - p[ci]) < tol]
            if len(run) < 3:
                continue
            run.sort(key=lambda x: _uv(x)[cj])
            gaps = np.diff([_uv(x)[cj] for x in run])
            if np.all(np.abs(gaps - gaps.mean()) < tol):
                for x in run:
                    used.add(id(x))
                lines.append(Group("line", run,
                                   note=f"{len(run)}x, spacing {gaps.mean():.2f}"))
    return lines, [h for h in holes if id(h) not in used]


def _find_mirrors(holes, tol=0.3):
    """Pairs mirrored across x=0 (world x is the near-universal symmetry)."""
    pairs = []
    used = set()
    for i, a in enumerate(holes):
        if id(a) in used:
            continue
        for b in holes[i + 1:]:
            if id(b) in used:
                continue
            m = a.perp.copy()
            m[0] = -m[0]
            if np.linalg.norm(m - b.perp) < tol and abs(a.bore_r - b.bore_r) < 0.15:
                used.update((id(a), id(b)))
                pairs.append(Group("mirror_pair", [a, b], note="mirrored in x"))
                break
    return pairs, [h for h in holes if id(h) not in used]


def detect(holes: list[Hole]) -> list[Group]:
    """Group a census. Same-axis, same-radius holes are considered together;
    rects are found first (they subsume mirrors), then lines, then pairs."""
    groups: list[Group] = []
    bins: dict[tuple, list[Hole]] = {}
    for h in holes:
        bins.setdefault((h.axis_name, round(h.bore_r / 0.1) * 0.1, h.status), []).append(h)
    for (_axis, _r, _status), hs in sorted(bins.items()):
        rects, rest = _find_rects(hs)
        lines, rest = _find_lines(rest)
        mirrors, rest = _find_mirrors(rest)
        groups += rects + lines + mirrors
        groups += [Group("single", [h]) for h in rest]
    return groups


def describe(groups: list[Group], claims: bool = True) -> str:
    from . import standards

    lines = []
    for g in groups:
        h = g.holes[0]
        uv = ", ".join(f"({_uv(x)[0]:.2f},{_uv(x)[1]:.2f})" for x in g.holes[:4])
        note = f"  [{g.note}]" if g.note else ""
        line = (f"{len(g.holes)}x r={g.r:.2f} {h.status:7s} axis {h.axis_name} "
                f"{g.kind:11s} {uv}{note}")
        if claims:
            cl = standards.classify_hole(
                g.r, h.status, float(np.median([x.depth for x in g.holes])))
            if cl and cl[0].confidence >= 0.35:
                line += f"   ~ maybe {cl[0]}"
        lines.append(line)
    if claims:
        pcs = standards.match_patterns([h for g in groups for h in g.holes])
        if pcs:
            lines.append("\nstandard patterns:")
            lines += [f"  {c}" for c in pcs]
    return "\n".join(lines)


def describe_with_clearances(groups, mesh, standoff=0.0) -> str:
    """describe() plus posed keep-out envelope checks for matched hardware."""
    from . import standards

    text = describe(groups)
    pcs = standards.match_patterns([h for g in groups for h in g.holes])
    cl = standards.describe_clearances(mesh, pcs, standoff)
    if cl:
        text += "\n\nclearance envelopes:\n" + cl
    return text
