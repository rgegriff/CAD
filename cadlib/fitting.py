"""2D geometric fitting for mesh sections: circles, polyline simplification,
and line/arc segmentation.

This is the shared math under the probe tools (`cad holes`, the profile
scripts): fit_circle recovers hole radii from section loops, simplify drops
collinear chord points, and fit_polyline goes one step further — it detects
*arc runs* in a dense polyline and emits them as center/radius/sweep instead
of chord vertices, so a traced profile comes back as a recipe (lines + arcs
with real radii) rather than point soup.
"""

from __future__ import annotations

import numpy as np


def _cross2(a, b):
    """z of the 2D cross product (np.cross on 2D vectors is deprecated)."""
    return a[..., 0] * b[1] - a[..., 1] * b[0]


def fit_circle(pts):
    """Least-squares circle through (n, 2) points -> (cx, cy, r, max_err)."""
    p = np.asarray(pts, dtype=float)
    x, y = p[:, 0], p[:, 1]
    A = np.c_[2 * x, 2 * y, np.ones(len(x))]
    b = x**2 + y**2
    c, *_ = np.linalg.lstsq(A, b, rcond=None)
    cx, cy, k = c
    r = np.sqrt(k + cx**2 + cy**2)
    err = np.abs(np.hypot(x - cx, y - cy) - r).max()
    return cx, cy, r, err


def simplify(p, tol=0.05):
    """Drop collinear points (perpendicular distance < tol) from a polyline."""
    p = np.asarray(p, dtype=float)
    keep = [0]
    i = 0
    while i < len(p) - 1:
        j = i + 2
        while j <= len(p) - 1:
            seg = p[j] - p[i]
            L = np.linalg.norm(seg)
            d = np.abs(_cross2(p[i + 1 : j] - p[i], seg / L)) if L else 1e9
            if np.max(d) > tol:
                break
            j += 1
        keep.append(j - 1)
        i = j - 1
    return p[keep]


def _sagitta(p):
    """Max perpendicular distance of interior points to the end-to-end chord."""
    chord = p[-1] - p[0]
    L = np.linalg.norm(chord)
    if L < 1e-9 or len(p) < 3:
        return 0.0
    return float(np.max(np.abs(_cross2(p[1:-1] - p[0], chord / L))))


def _line_extent(p, i, tol):
    """Furthest j such that p[i..j] is collinear within tol."""
    j = i + 2
    while j <= len(p) - 1:
        seg = p[j] - p[i]
        L = np.linalg.norm(seg)
        d = np.abs(_cross2(p[i + 1 : j] - p[i], seg / L)) if L else 1e9
        if np.max(d) > tol:
            break
        j += 1
    return j - 1


def _arc_extent(p, i, tol, r_max):
    """Furthest j such that p[i..j] fits one circle within tol, else None."""
    best = None
    j = i + 4  # need >= 5 points for a meaningful fit
    while j <= len(p) - 1:
        cx, cy, r, err = fit_circle(p[i : j + 1])
        if err > tol or r > r_max:
            break
        best = (j, cx, cy, r)
        j += 1
    return best


def _gap_split(p, i, ja, cx, cy, r, tol):
    """Shrink an arc run so it never spans an unsupported gap.

    Section points come from triangle-edge crossings, so a flat face
    contributes only its corners: a circle fitted through every sampled
    point can still bulge far from the true shape between two sparse
    samples (a round tip truncated by a flat edge fits as one wild arc).
    If the arc's sagitta between consecutive samples exceeds what the
    evidence supports, end the arc at the gap — the gap becomes a line."""
    for k in range(i, ja):
        chord = np.linalg.norm(p[k + 1] - p[k])
        if chord >= 2 * r:
            return k
        sag = r - np.sqrt(max(r * r - (chord / 2) ** 2, 0.0))
        if sag > max(2.5 * tol, 0.15):
            return k
    return ja


def fit_polyline(p, tol=0.05, r_max=80.0):
    """Segment a dense polyline into lines and arcs.

    Returns a list of segments:
        ("line", start_xy, end_xy)
        ("arc", start_xy, mid_xy, end_xy, center_xy, radius, sweep_deg)
    mid_xy is recomputed at the ANGULAR midpoint of the fitted arc — never
    a raw sample — so it is always well separated from the endpoints and
    maps safely onto CadQuery's ``threePointArc``. Closed loops are treated
    as open at p[0]; an arc that crosses the seam comes back as two arcs.
    """
    p = np.asarray(p, dtype=float)
    segments = []
    i = 0
    n = len(p)
    while i < n - 1:
        jl = _line_extent(p, i, tol)
        arc = _arc_extent(p, i, tol, r_max)
        use_arc = False
        if arc is not None:
            ja, cx, cy, r = arc
            ja = _gap_split(p, i, ja, cx, cy, r, tol)
            if ja > i + 3:
                cx, cy, r, _err = fit_circle(p[i : ja + 1])
            if ja > jl + 1 and _sagitta(p[i : ja + 1]) > 2 * tol:
                use_arc = True
        if use_arc:
            a0 = np.arctan2(p[i][1] - cy, p[i][0] - cx)
            a1 = np.arctan2(p[ja][1] - cy, p[ja][0] - cx)
            am = np.arctan2(p[(i + ja) // 2][1] - cy, p[(i + ja) // 2][0] - cx)
            # sweep from a0 to a1 passing through the interior sample
            sweep = (a1 - a0) % (2 * np.pi)
            if not ((am - a0) % (2 * np.pi)) <= sweep:
                sweep -= 2 * np.pi
            # mid at the angular middle: numerically safe for threePointArc
            amid = a0 + sweep / 2
            mid = (float(cx + r * np.cos(amid)), float(cy + r * np.sin(amid)))
            segments.append(
                ("arc", tuple(p[i]), mid, tuple(p[ja]),
                 (float(cx), float(cy)), float(r), float(np.degrees(sweep)))
            )
            i = ja
        else:
            segments.append(("line", tuple(p[i]), tuple(p[jl])))
            i = jl
    return segments


def poly_area(p):
    """Shoelace area of a closed polyline (first point != last is fine)."""
    p = np.asarray(p, dtype=float)
    x, y = p[:, 0], p[:, 1]
    return 0.5 * abs(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def classify_loop(pts, circle_err=0.3):
    """(shape, params) for a closed section loop: "circle" {cx, cy, r, err}
    or "obround"/"roundrect" {cx, cy, w, h, corner_r, area}.

    The same brain used by cavity stations and the slot census: circles by
    fit + w~h symmetry, else bbox + corner radius recovered from the area
    deficit; an obround is a roundrect whose corners use the full half-width.
    """
    p = np.asarray(pts, dtype=float)
    cx, cy, r, err = fit_circle(p)
    (x0, y0), (x1, y1) = p.min(0), p.max(0)
    w, h = x1 - x0, y1 - y0
    area = poly_area(p)
    sym = abs(w - h) < 0.05 * max(w, h)
    if err < circle_err and sym:
        return "circle", dict(cx=float(cx), cy=float(cy), r=float(r),
                              err=float(err))
    rc = float(np.sqrt(max((w * h - area) / (4 - np.pi), 0.0)))
    full_corner = abs(rc - min(w, h) / 2) < 0.1 * min(w, h)
    if sym and full_corner:
        return "circle", dict(cx=float((x0 + x1) / 2), cy=float((y0 + y1) / 2),
                              r=float((w + h) / 4), err=float(err))
    shape = "obround" if abs(rc - min(w, h) / 2) < 0.15 * min(w, h) else "roundrect"
    return shape, dict(cx=float((x0 + x1) / 2), cy=float((y0 + y1) / 2),
                       w=float(w), h=float(h), corner_r=rc, area=float(area))


def describe_segments(segments, fmt="{:.2f}"):
    """Human-readable one-liner per segment."""
    out = []
    for s in segments:
        if s[0] == "line":
            _, a, b = s
            out.append(f"line ({fmt.format(a[0])},{fmt.format(a[1])}) -> "
                       f"({fmt.format(b[0])},{fmt.format(b[1])})")
        else:
            _, a, _, b, c, r, sweep = s
            out.append(f"arc  r={r:.2f} c=({fmt.format(c[0])},{fmt.format(c[1])}) "
                       f"{abs(sweep):.0f}deg ({fmt.format(a[0])},{fmt.format(a[1])}) -> "
                       f"({fmt.format(b[0])},{fmt.format(b[1])})")
    return out
