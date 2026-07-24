"""Hardware-standards knowledge base: turn measured features into *claims*.

A hole diameter or a bolt-pattern spacing is a fact; "this is probably an
M3 heat-set insert" is a claim with a confidence. This module holds a
curated table of the hardware that shows up in printed mechanical parts —
screw clearances, heat-set inserts, bearings, motor pilots, fan and SBC
mounting patterns — and matches census output against it.

Confidence is a transparent formula, not a learned model: a smooth score
of dimensional residual against a tolerance scale, adjusted by rule
evidence (status/depth agreement, pattern completeness). It's meant to be
read as "how hard should the human look at this suggestion", nothing more.
Every entry here is only as good as its numbers — extend the tables with
care and cite what you add.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

# ---------------------------------------------------------------------------
# knowledge tables (diameters in mm)
# ---------------------------------------------------------------------------

# name, nominal hole Ø, (Ø tolerance scale), expects THROUGH?, depth range or None
HOLE_TYPES = [
    ("M2 clearance",        2.4, 0.25, True,  None),
    ("M2.5 clearance",      2.9, 0.25, True,  None),
    ("M3 close clearance",  3.2, 0.15, True,  None),
    ("M3 clearance",        3.4, 0.25, True,  None),
    ("M4 clearance",        4.5, 0.30, True,  None),
    ("M5 clearance",        5.5, 0.30, True,  None),
    ("M3 self-tap pilot",   2.7, 0.30, False, (4.0, 20.0)),
    ("M2.5 heat-set insert", 3.6, 0.30, False, (3.0, 8.0)),
    ("M3 heat-set insert",  4.1, 0.35, False, (3.5, 8.5)),
    ("M4 heat-set insert",  5.6, 0.35, False, (4.5, 10.0)),
    ("M5 heat-set insert",  6.4, 0.35, False, (5.5, 11.0)),
    ("O5 shaft clearance",  5.3, 0.30, True,  None),
    ("O8 rod/shaft",        8.2, 0.35, True,  None),
    ("625/688 bearing pocket", 16.0, 0.40, None, None),
    ("608 bearing pocket", 22.0, 0.40, None,  None),
    ("NEMA17/14 pilot",    22.3, 0.60, None,  None),
    ("NEMA23 pilot",       38.3, 0.70, None,  None),
]

# name, (pattern W, H), screw Ø nominal, extra info (board outline etc.)
RECT_PATTERNS = [
    ("NEMA14 motor",       (26.0, 26.0),  3.4, "26mm square, M3"),
    ("NEMA17 motor",       (31.0, 31.0),  3.4, "31mm square, M3, O22 pilot"),
    ("NEMA23 motor",       (47.14, 47.14), 5.0, "47.14mm square, M5"),
    ("25mm fan",           (20.0, 20.0),  2.9, "2510 axial"),
    ("30mm fan",           (24.0, 24.0),  3.4, "3010 axial"),
    ("40mm fan",           (32.0, 32.0),  3.4, "4010/4020 axial"),
    ("50mm fan",           (40.0, 40.0),  4.5, "5010 axial"),
    ("60mm fan",           (50.0, 50.0),  4.5, "6015/6025 axial"),
    ("80mm fan",           (71.5, 71.5),  4.5, "8025 axial"),
    ("92mm fan",           (82.5, 82.5),  4.5, "9225 axial"),
    ("120mm fan",          (105.0, 105.0), 4.5, "12025 axial"),
    ("Raspberry Pi B-size", (58.0, 49.0), 2.7, "Pi 1B+/2/3/4/5, M2.5; board 85x56"),
    ("Raspberry Pi Zero",  (58.0, 23.0),  2.7, "Zero/Zero 2, M2.5; board 65x30"),
    ("Raspberry Pi Pico",  (47.0, 11.4),  2.1, "M2; board 51x21"),
]

# name, hole pitch along a line, screw Ø, info
LINE_PATTERNS = [
    ("MGN9 rail",  20.0, 3.4, "M3, 20mm pitch"),
    ("MGN12 rail", 25.0, 3.4, "M3, 25mm pitch"),
    ("2020 extrusion", 20.0, 5.3, "M5 into t-nuts, 20mm pitch"),
]


@dataclass
class Claim:
    label: str
    confidence: float          # 0..1
    detail: str = ""
    holes: list = field(default_factory=list)

    def __str__(self):
        d = f" ({self.detail})" if self.detail else ""
        return f"{self.label}{d} — {self.confidence * 100:.0f}%"


def _score(residual, scale):
    """Smooth 1 -> 0 as residual grows past the tolerance scale."""
    return float(max(0.0, 1.0 - (residual / (2 * scale)) ** 2))


# ---------------------------------------------------------------------------
# hole-type classification
# ---------------------------------------------------------------------------

def classify_hole(r: float, status: str | None = None,
                  depth: float | None = None, top_n: int = 1) -> list[Claim]:
    """Claims for a single hole's diameter + status/depth evidence."""
    d = 2 * r
    claims = []
    for name, nom, scale, wants_through, depth_rng in HOLE_TYPES:
        c = _score(abs(d - nom), scale)
        if c <= 0.15:
            continue
        # rule evidence: status and depth agreement nudge, disagreement cuts
        if wants_through is not None and status in ("THROUGH", "BLIND"):
            agrees = (status == "THROUGH") == wants_through
            c *= 1.1 if agrees else 0.55
        if depth_rng and depth is not None:
            lo, hi = depth_rng
            c *= 1.1 if lo <= depth <= hi else 0.6
        claims.append(Claim(name, min(c, 0.98), f"O{nom:.1f} vs O{d:.2f}"))
    claims.sort(key=lambda c: -c.confidence)
    return claims[:top_n]


# ---------------------------------------------------------------------------
# pattern matching: subsets of holes vs standard bolt patterns
# ---------------------------------------------------------------------------

def _uv(h):
    from .holes import _UV

    if h.axis_name in _UV:
        _, ui, _, vi = _UV[h.axis_name]
        return float(h.perp[ui]), float(h.perp[vi])
    return float(h.perp[0]), float(h.perp[2])


def match_patterns(holes, tol=0.7, top_n=3) -> list[Claim]:
    """Find standard bolt patterns among censused holes — including partial
    ones (3 of 4 NEMA corners is the classic printed-part move). Works on
    raw holes, not pattern groups, so mixed depth/status can't hide a match.
    """
    claims = []
    by_axis: dict = {}
    for h in holes:
        if getattr(h, "kind", "hole") != "hole":
            continue
        by_axis.setdefault(h.axis_name, []).append(h)

    for axis_holes in by_axis.values():
        pts = np.array([_uv(h) for h in axis_holes])
        rs = np.array([h.bore_r for h in axis_holes])
        n = len(axis_holes)
        # rectangles: for every pair at distance W (or H), grow to corners
        for name, (W, H), screw_d, info in RECT_PATTERNS:
            best = None
            for i in range(n):
                for j in range(i + 1, n):
                    dv = np.abs(pts[j] - pts[i])
                    # the pair must span one edge of the rect
                    for (a, b) in ((W, H), (H, W)):
                        if abs(dv[0] - a) > tol or dv[1] > tol:
                            continue
                        # look for the other two corners
                        for sign in (1, -1):
                            extra = [pts[i] + [0, sign * b],
                                     pts[j] + [0, sign * b]]
                            found, resid, used = 2, abs(dv[0] - a), [i, j]
                            for c in extra:
                                dd = np.linalg.norm(pts - c, axis=1)
                                k = int(dd.argmin())
                                if dd[k] < tol and k not in used:
                                    found += 1
                                    used.append(k)
                                    resid = max(resid, float(dd[k]))
                            if found < 3:
                                continue
                            conf = _score(resid, 0.5) * (0.6 + 0.133 * found)
                            # screw diameter agreement
                            dmed = 2 * float(np.median(rs[used]))
                            conf *= 0.6 + 0.4 * _score(abs(dmed - screw_d), 0.4)
                            if best is None or conf > best.confidence:
                                # center of the FULL rect, not the found subset
                                cen = (pts[i] + pts[j]) / 2 + [0, sign * b / 2]
                                best = Claim(
                                    name, min(conf, 0.98),
                                    f"{found}/4 corners, center "
                                    f"({cen[0]:.2f}, {cen[1]:.2f}); {info}",
                                    holes=[axis_holes[k] for k in used])
            if best is not None and best.confidence > 0.3:
                claims.append(best)
        # lines: 3+ evenly spaced at a standard pitch
        for name, pitch, screw_d, info in LINE_PATTERNS:
            for ci, cj in ((0, 1), (1, 0)):
                for i in range(n):
                    run = [k for k in range(n)
                           if abs(pts[k][ci] - pts[i][ci]) < tol]
                    if len(run) < 3:
                        continue
                    run.sort(key=lambda k: pts[k][cj])
                    gaps = np.diff([pts[k][cj] for k in run])
                    if not len(gaps) or np.any(np.abs(gaps - pitch) > tol):
                        continue
                    resid = float(np.max(np.abs(gaps - pitch)))
                    conf = _score(resid, 0.5) * min(1.0, 0.5 + 0.166 * len(run))
                    dmed = 2 * float(np.median(rs[run]))
                    conf *= 0.6 + 0.4 * _score(abs(dmed - screw_d), 0.4)
                    if conf > 0.3:
                        claims.append(Claim(name, min(conf, 0.98),
                                            f"{len(run)} holes, {info}",
                                            holes=[axis_holes[k] for k in run]))
                    break
    # dedupe: keep the best claim per (label, frozenset of holes)
    seen: dict = {}
    for c in claims:
        key = (c.label, frozenset(id(h) for h in c.holes))
        if key not in seen or c.confidence > seen[key].confidence:
            seen[key] = c
    out = sorted(seen.values(), key=lambda c: -c.confidence)
    return out[:top_n]


def classify_bore(r: float) -> list[Claim]:
    """Claims for large bores (motor pilots, bearing pockets)."""
    return [c for c in classify_hole(r, top_n=2)
            if any(k in c.label for k in ("pilot", "pocket", "rod", "shaft"))]
