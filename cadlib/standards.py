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
    from .views import _plane_basis

    _, u, v = _plane_basis(h.axis)
    return float(h.perp @ u), float(h.perp @ v)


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


# ---------------------------------------------------------------------------
# clearance envelopes — what the matched hardware OCCUPIES
# ---------------------------------------------------------------------------
# Procedural keep-out solids in the pattern's local frame: origin at the
# pattern center ON the mount plane, +z = away from the part (board/body
# side). A pattern claim + these = an automatic posed clearance check; the
# match IS the pose. Numbers are keep-outs, not exact part models — err fat.

def _box(x0, y0, z0, x1, y1, z1):
    import trimesh

    b = trimesh.creation.box((x1 - x0, y1 - y0, z1 - z0))
    b.apply_translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    return b


def _pi_b(standoff=0.0):
    """Pi 1B+/2/3/4/5 keep-out. Holes 3.5 from three board edges; the far
    board end (+x, USB/ETH tower) runs 23.5 past the pattern."""
    import trimesh

    s = standoff
    return trimesh.util.concatenate([
        _box(-32.5, -28, s - 1.0, 52.5, 28, s),        # under-board solder pads
        _box(-32.5, -28, s, 52.5, 28, s + 1.6),        # board
        _box(-32.5, -28, s + 1.6, 35, 28, s + 6.6),    # general components
        _box(-27, 22, s + 1.6, 24, 28, s + 10.3),      # GPIO 40-pin block
        _box(35, -26, s + 1.6, 54.5, 26, s + 17.6),    # USB/ETH tower (+2 overhang)
    ])


def _pi_zero(standoff=0.0):
    import trimesh

    s = standoff
    return trimesh.util.concatenate([
        _box(-32.5, -15, s - 1.0, 32.5, 15, s + 1.6),  # pads + board
        _box(-32.5, -15, s + 1.6, 32.5, 15, s + 4.6),  # low components
        _box(-25.5, 9, s + 1.6, 25.5, 15, s + 10.3),   # GPIO strip
    ])


def _nema(size, length):
    def build(standoff=0.0):
        h = size / 2
        return _box(-h, -h, standoff, h, h, standoff + length)
    return build


def _fan(frame, thick):
    def build(standoff=0.0):
        h = frame / 2
        return _box(-h, -h, standoff, h, h, standoff + thick)
    return build


# label -> (builder, note). Everything occupies +z = AWAY from the part
# face it mounts on; the check tries both faces. Pilot bosses/hubs are
# deliberately omitted — they engage bores by design and would false-alarm.
ENVELOPES = {
    "Raspberry Pi B-size": (_pi_b, "pads 1mm under board; USB/ETH tower +x"),
    "Raspberry Pi Zero": (_pi_zero, "pads 1mm under board"),
    "NEMA14 motor": (_nema(35.3, 36.0), "body 35.3sq x 36 off the face"),
    "NEMA17 motor": (_nema(42.3, 48.0), "body 42.3sq x 48 off the face"),
    "NEMA23 motor": (_nema(56.4, 56.0), "body 56.4sq x 56 off the face"),
    "40mm fan": (_fan(40, 10.5), "4010 frame off the face"),
    "30mm fan": (_fan(30, 10.5), "3010 frame off the face"),
    "60mm fan": (_fan(60, 15.5), "6015 frame off the face"),
}

_ORIENTS = [("0deg", 0.0), ("180deg", np.pi)]


def clearance_check(mesh, claim: Claim, standoff=0.0):
    """Pose the claimed hardware's keep-out envelope on the part and
    measure the overlap, for every viable side and orientation.

    Returns [(side, orient, overlap_mm3)] sorted best-first, or None if
    the claim has no envelope or no open mounting side. The pattern match
    is the pose: plane from the holes' open ends, center from the claim,
    orientation ambiguity enumerated instead of guessed."""
    import trimesh

    from .holes import _UV

    if claim.label not in ENVELOPES or not claim.holes:
        return None
    builder, _note = ENVELOPES[claim.label]
    hs = claim.holes
    a = hs[0].axis
    if hs[0].axis_name in _UV:
        _, ui, _, vi = _UV[hs[0].axis_name]
        u = np.zeros(3)
        u[ui] = 1.0
        v = np.zeros(3)
        v[vi] = 1.0
    else:
        from .views import _plane_basis

        _, u, v = _plane_basis(a)
    # pattern center in world
    import re

    m = re.search(r"center \(([-\d.]+), ([-\d.]+)\)", claim.detail)
    if m:
        cu, cv = float(m.group(1)), float(m.group(2))
    else:
        uv = np.array([_uv(h) for h in hs])
        cu, cv = uv.mean(axis=0)
    results = []
    for side in (1, -1):
        key = "hi" if side > 0 else "lo"
        if not any(h.ends.get(key, {}).get("air") for h in hs):
            continue
        t_plane = max(h.t1 for h in hs) if side > 0 else min(h.t0 for h in hs)
        for oname, ang in _ORIENTS:
            env = builder(standoff)
            R = np.eye(4)
            R[:3, :3] = trimesh.transformations.rotation_matrix(ang, [0, 0, 1])[:3, :3]
            env.apply_transform(R)
            # world frame: local x->u, y->side*v (keeps det +1), z->side*a
            W = np.eye(4)
            W[:3, 0], W[:3, 1], W[:3, 2] = u, side * v, side * a
            W[:3, 3] = cu * u + cv * v + a * t_plane
            env.apply_transform(W)
            hit = trimesh.boolean.intersection([mesh, env], engine="manifold",
                                               check_volume=False)
            vol = float(abs(hit.volume)) if len(hit.faces) else 0.0
            results.append((("+" if side > 0 else "-") + hs[0].axis_name.lower(),
                            oname, vol))
    results.sort(key=lambda r: r[2])
    return results or None


def describe_clearances(mesh, claims, standoff=0.0) -> str:
    lines = []
    for c in claims:
        if c.confidence < 0.5:
            continue
        res = clearance_check(mesh, c, standoff)
        if res is None:
            continue
        note = ENVELOPES[c.label][1]
        best = res[0]
        fit = "FITS" if best[2] < 1.0 else f"blocked ({best[2]:.0f} mm3 overlap)"
        lines.append(f"  {c.label} envelope ({note}), standoff {standoff}:")
        for side, oname, vol in res:
            tag = "fits" if vol < 1.0 else f"{vol:.0f} mm3 overlap"
            lines.append(f"    side {side}, {oname}: {tag}")
        lines.append(f"    -> best: side {best[0]} {best[1]}, {fit}")
    return "\n".join(lines)
