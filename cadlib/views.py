"""`cad views` — annotated SVG engineering views of a mesh or part.

Part of S5 (emission): the scaffold's visual dossier. Orthographic
projections (top / bottom / front / side) drawn as real line drawings —
silhouette plus projected *feature edges* (creases between camera-facing
faces), depth-cued so near structure reads darker than buried structure.
When the part has a dominant tilted planar face (a fan plate, a sloped
deck), an *auxiliary view* looks straight down its normal, because holes
drilled into that face are invisible to the XYZ frames.

Annotation honesty rules:
- a hole is only annotated in a view its OPEN end faces — a bottom sheet
  never ghosts the top block's buried counterbores;
- the side view also draws in-plane holes as dashed bore outlines, so a
  reader sees that the tilted-face inserts and the y-drilled wells run in
  different directions.

Cut-aways land at the station that reveals the most *enclosed* internal
structure (interior rings), not the busiest wall clutter. Everything is
hand-rolled SVG: no rendering deps, crisp lines, selectable text, mm.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

# view name -> (normal, u basis, v basis): looking along -normal, u right, v up
VIEWS = {
    "top":    ((0, 0, 1),  (1, 0, 0),  (0, 1, 0)),
    "bottom": ((0, 0, -1), (1, 0, 0),  (0, -1, 0)),
    "front":  ((0, -1, 0), (1, 0, 0),  (0, 0, 1)),
    "side":   ((1, 0, 0),  (0, 1, 0),  (0, 0, 1)),
}
_INPLANE = {"side"}          # views that also draw in-plane bores, dashed

_THROUGH, _BLIND = "#1565c0", "#c62828"
_INK, _FILL, _DIM, _EDGE = "#263238", "#eceff1", "#607d8b", "#455a64"
_CHAR_W = 1.9                # ~mm per character at font-size 3.2
_ROW_H = 5.0                 # label row pitch


def _plane_basis(n, up_hint=(0, 0, 1.0)):
    n = np.asarray(n, dtype=float)
    n = n / np.linalg.norm(n)
    up = np.asarray(up_hint, dtype=float)
    if abs(up @ n) > 0.95:
        up = np.array([1.0, 0, 0])
    u = np.cross(up, n)
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    return n, u, v


def aux_normals(mesh, min_frac=0.04, max_n=2):
    """Dominant tilted planar directions: outward normals of big flat face
    clusters that sit off the XYZ axes. These are the faces that deserve a
    true auxiliary view (and an extra census axis)."""
    from collections import defaultdict

    n = mesh.face_normals
    a = mesh.area_faces
    tilted = np.abs(n).max(axis=1) < 0.97
    if not tilted.any():
        return []
    acc: dict = defaultdict(float)
    for k, ai in zip(map(tuple, np.round(n[tilted] * 20).astype(int)), a[tilted]):
        acc[k] += ai
    out = []
    for k, area in sorted(acc.items(), key=lambda kv: -kv[1]):
        if area < min_frac * a.sum() or len(out) == max_n:
            break
        v = np.array(k, dtype=float)
        v /= np.linalg.norm(v)
        if any(abs(v @ o) > 0.95 for o in out):
            continue
        out.append(v)
    return out


def _rotated(mesh, n, u, v):
    """Copy of mesh rotated so u->x, v->y, n->z."""
    R = np.eye(4)
    R[:3, :3] = np.array([u, v, n], dtype=float)
    m = mesh.copy()
    m.apply_transform(R)
    return m


def _outline(rm):
    """Projected silhouette polygons of a z-facing rotated mesh.

    trimesh.projected is fast but its internal union can throw
    TopologyException on messy meshes; fall back to a snap-rounded union
    of the raw triangle shadows, which is slower but doesn't care."""
    try:
        return rm.projected(normal=[0, 0, 1]).polygons_full
    except Exception:
        import shapely
        from shapely.geometry import Polygon

        tris = rm.triangles[:, :, :2]
        a = np.abs(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])) / 2
        polys = [Polygon(t) for t in tris[a > 1e-4]]
        merged = shapely.union_all(polys, grid_size=0.01)
        out = list(merged.geoms) if hasattr(merged, "geoms") else [merged]
        return [p for p in out if p.geom_type == "Polygon" and p.area > 0.5]


def _feature_edges(rm, min_angle=32.0):
    """Projected crease edges of camera-facing faces + their view depth.

    Returns (segments (n,2,2), depth (n,)) — depth is the mean camera-axis
    coordinate, larger = nearer. No occlusion test; depth cueing does the
    decluttering instead."""
    ang = rm.face_adjacency_angles
    keep = ang > np.radians(min_angle)
    fa = rm.face_adjacency[keep]
    nz = rm.face_normals[:, 2]
    facing = (nz[fa[:, 0]] > 0.03) | (nz[fa[:, 1]] > 0.03)
    edges = rm.face_adjacency_edges[keep][facing]
    pts = rm.vertices[edges]
    segs = pts[:, :, :2]
    length = np.linalg.norm(segs[:, 1] - segs[:, 0], axis=1)
    ok = length > 0.25
    return segs[ok], pts[ok, :, 2].mean(axis=1)


def _edges_svg(segs, depth):
    """Depth-cued edge bands: near dark, buried faint. On thin parts the
    whole depth range is a few mm and burying nothing — raise the floor so
    detail doesn't vanish just because the part is flat."""
    if not len(segs):
        return []
    rng = float(depth.max() - depth.min())
    floor = 0.55 if rng < 12 else 0.18
    ops = np.linspace(0.95, floor, 3)
    out = []
    qs = np.quantile(depth, [1 / 3, 2 / 3])
    bands = np.digitize(depth, qs)                  # 0 far .. 2 near
    for band, op in ((2, ops[0]), (1, ops[1]), (0, ops[2])):
        sel = segs[bands == band]
        if not len(sel):
            continue
        d = "".join(f"M{a[0]:.2f},{-a[1]:.2f} L{b[0]:.2f},{-b[1]:.2f} "
                    for a, b in sel)
        out.append(f'<path d="{d}" fill="none" stroke="{_EDGE}" '
                   f'stroke-width="0.12" opacity="{op:.2f}"/>')
    return out


def _polys_svg(polys, fill, stroke, extra=""):
    out = []
    for poly in polys:
        rings = [np.asarray(poly.exterior.coords)] + \
                [np.asarray(i.coords) for i in poly.interiors]
        d = ""
        for ring in rings:
            d += "M" + " L".join(f"{x:.2f},{-y:.2f}" for x, y in ring) + " Z "
        out.append(f'<path d="{d}" fill="{fill}" stroke="{stroke}" '
                   f'stroke-width="0.25" fill-rule="evenodd" {extra}/>')
    return out


def _dim_line(x0, y0, x1, y1, text):
    """A dimension line with end ticks and centered text (SVG y already flipped)."""
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    horiz = abs(y1 - y0) < 1e-6
    tick = (f'<line x1="{x0}" y1="{y0 - 2}" x2="{x0}" y2="{y0 + 2}"/>'
            f'<line x1="{x1}" y1="{y1 - 2}" x2="{x1}" y2="{y1 + 2}"/>') if horiz else \
           (f'<line x1="{x0 - 2}" y1="{y0}" x2="{x0 + 2}" y2="{y0}"/>'
            f'<line x1="{x1 - 2}" y1="{y1}" x2="{x1 + 2}" y2="{y1}"/>')
    anchor = "middle" if horiz else "start"
    tx, ty = (mx, my - 1.5) if horiz else (mx + 2, my + 1)
    return (f'<g stroke="{_DIM}" stroke-width="0.2">'
            f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y1}"/>{tick}</g>'
            f'<text x="{tx}" y="{ty}" font-size="3.2" fill="{_DIM}" '
            f'text-anchor="{anchor}">{text}</text>')


def _facing(h, n):
    """True when the hole's open end looks at this view's camera."""
    s = float(h.axis @ n)
    entry = "hi" if s > 0 else "lo"
    return bool(h.ends.get(entry, {}).get("air", True))


def _annotate_holes(groups, n, u, v, bounds):
    """Circles + one leader label per pattern group, for holes whose axis
    matches the view AND whose open end faces the camera.

    Returns (svg_parts, label_col_width, label_rows) so the sheet can size
    itself around the text instead of clipping it.
    """
    n = np.asarray(n, dtype=float)
    parts, callouts = [], []
    for g in groups:
        aligned = [h for h in g.holes
                   if abs(abs(h.axis @ n) - 1) < 0.02 and _facing(h, n)]
        if not aligned:
            continue
        col = _THROUGH if aligned[0].status == "THROUGH" else _BLIND
        status = "THRU" if aligned[0].status == "THROUGH" else "BLIND"
        pts = []
        for h in aligned:
            x, y = float(h.perp @ u), float(h.perp @ v)
            pts.append((x, y))
            parts.append(
                f'<circle cx="{x:.2f}" cy="{-y:.2f}" r="{h.bore_r:.2f}" '
                f'fill="none" stroke="{col}" stroke-width="0.35"/>'
                f'<path d="M{x - 1:.2f},{-y:.2f} H{x + 1:.2f} M{x:.2f},{-y - 1:.2f} '
                f'V{-y + 1:.2f}" stroke="{col}" stroke-width="0.15"/>'
            )
        tag = f"{len(aligned)}x " if len(aligned) > 1 else ""
        note = f" [{g.note}]" if g.note and len(aligned) > 1 else ""
        anchor = max(pts, key=lambda p: p[0])       # rightmost hole leads
        callouts.append((anchor, col, f"{tag}Ø{2 * g.r:.2f} {status}{note}"))
    if not callouts:
        return parts, 0, 0

    # leader routing: label rows sorted to match the anchors' vertical
    # order (so leaders can't swap past each other), each leader riding its
    # own vertical channel in a corridor right of the part — elbows, not a
    # cat's cradle of diagonals
    callouts.sort(key=lambda c: -c[0][1])
    x_right = bounds[1][0]
    y_top = bounds[1][1]
    corridor = 3.0 + 1.1 * len(callouts)
    lx = x_right + corridor
    labels = []
    for i, ((hx, hy), col, text) in enumerate(callouts):
        row_y = y_top - i * _ROW_H
        ch_x = x_right + 2.0 + 1.1 * i
        d = (f"M{hx:.2f},{-hy:.2f} L{ch_x:.2f},{-hy:.2f} "
             f"L{ch_x:.2f},{-row_y:.2f} L{lx + 0.5:.2f},{-row_y:.2f}")
        labels.append(
            f'<path d="{d}" fill="none" stroke="{col}" stroke-width="0.15" '
            f'stroke-dasharray="1,0.7"/>'
            f'<text x="{lx + 1:.2f}" y="{-row_y + 1:.2f}" font-size="3.2" '
            f'fill="{col}">{text}</text>'
        )
    col_w = corridor + 2 + _CHAR_W * max(len(c[2]) for c in callouts)
    return parts + labels, col_w, len(callouts)


def _inplane_holes(groups, n, u, v, cap=12):
    """Dashed bore outlines for holes lying IN the view plane — this is
    how the side view shows that the tilted-face inserts and the y-drilled
    holes run in different directions. Capped: on hole-dense parts an
    exhaustive set is a hairball; the biggest bores carry the message."""
    n = np.asarray(n, dtype=float)
    cands = [h for g in groups for h in g.holes if abs(h.axis @ n) <= 0.05]
    cands.sort(key=lambda h: -(h.bore_r * h.depth))
    parts = []
    for h in cands[:cap]:
        e0, e1 = h.point(h.t0), h.point(h.t1)
        p0 = np.array([e0 @ u, e0 @ v])
        p1 = np.array([e1 @ u, e1 @ v])
        d = p1 - p0
        length = np.linalg.norm(d)
        if length < 0.3:
            continue
        w = np.array([-d[1], d[0]]) / length * h.bore_r
        col = _THROUGH if h.status == "THROUGH" else _BLIND
        corners = [p0 + w, p1 + w, p1 - w, p0 - w]
        path = "M" + " L".join(f"{c[0]:.2f},{-c[1]:.2f}" for c in corners) + " Z"
        parts.append(
            f'<path d="{path}" fill="none" stroke="{col}" '
            f'stroke-width="0.22" stroke-dasharray="1.2,0.8" opacity="0.85"/>'
        )
    return parts


def _aux_face_bounds(rm, plane_tol=0.5):
    """(u, v) extent of THE face an aux view was made for: the coplanar
    camera-facing cluster at the modal plane offset. An aux sheet still
    draws the whole part, but its dimensions should measure the face."""
    from collections import defaultdict

    flat = rm.face_normals[:, 2] > 0.999
    if not flat.any():
        return None
    z = rm.triangles_center[flat][:, 2]
    a = rm.area_faces[flat]
    acc: dict = defaultdict(float)
    for k, ai in zip(np.round(z / plane_tol).astype(int), a):
        acc[k] += ai
    z0 = max(acc.items(), key=lambda kv: kv[1])[0] * plane_tol
    idx = np.where(flat)[0][np.abs(z - z0) <= plane_tol]
    pts = rm.vertices[np.unique(rm.faces[idx])][:, :2]
    return pts.min(0), pts.max(0)


def _sheet(name, title, body, bounds, extra_right=6.0, extra_bottom=0.0,
           dim_bounds=None):
    (x0, y0), (x1, y1) = bounds
    (dx0, dy0), (dx1, dy1) = dim_bounds or bounds
    pad = 18
    # the header must fit too: ~2.4mm/char at font-size 4.2
    header_w = 2.4 * len(f"{name} — {title}") + 4
    vb = (x0 - pad, -(y1 + pad),
          max((x1 - x0) + 2 * pad + extra_right, header_w + pad),
          (y1 - y0) + 2 * pad + extra_bottom)
    dims = (
        _dim_line(dx0, -(y0 - pad / 2), dx1, -(y0 - pad / 2), f"{dx1 - dx0:.2f}")
        + _dim_line(x0 - pad / 2, -dy0, x0 - pad / 2, -dy1, f"{dy1 - dy0:.2f}")
        + f'<g stroke="{_INK}" stroke-width="0.6">'
          f'<line x1="{x0}" y1="{-(y0 - pad + 4)}" x2="{x0 + 10}" y2="{-(y0 - pad + 4)}"/></g>'
          f'<text x="{x0 + 12}" y="{-(y0 - pad + 3)}" font-size="3" fill="{_INK}">10 mm</text>'
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb[0]:.1f} {vb[1]:.1f} '
        f'{vb[2]:.1f} {vb[3]:.1f}" width="{vb[2] * 8:.0f}" height="{vb[3] * 8:.0f}" '
        f'font-family="sans-serif">'
        f'<defs><pattern id="hatch" width="1.6" height="1.6" '
        f'patternTransform="rotate(45)" patternUnits="userSpaceOnUse">'
        f'<line x1="0" y1="0" x2="0" y2="1.6" stroke="#90a4ae" stroke-width="0.35"/>'
        f"</pattern></defs>"
        f'<text x="{x0}" y="{-(y1 + pad - 5)}" font-size="4.2" fill="{_INK}" '
        f'font-weight="bold">{name} — {title}</text>'
        + "".join(body) + dims + "</svg>"
    )


def _bounds(polys):
    pts = np.vstack([np.asarray(p.exterior.coords) for p in polys])
    return pts.min(0), pts.max(0)


def _section_polys(sec):
    """Section -> polygons in the rotated-mesh (u, v) frame, healed."""
    from shapely.errors import GEOSException
    from shapely.geometry import Polygon
    from shapely.validation import make_valid

    planar, T = sec.to_2D()
    Tt = np.asarray(T).T

    def back(ring):
        q = np.c_[ring, np.zeros(len(ring)), np.ones(len(ring))] @ Tt
        return q[:, :2]

    polys = []
    for poly in planar.polygons_full:
        raw = Polygon(
            back(np.asarray(poly.exterior.coords)),
            [back(np.asarray(i.coords)) for i in poly.interiors],
        )
        fixed = make_valid(raw)
        for g in (fixed.geoms if hasattr(fixed, "geoms") else [fixed]):
            if g.geom_type == "Polygon" and g.area > 0.05:
                polys.append(g)
    try:
        import shapely as _sh

        merged = _sh.union_all(polys, grid_size=0.01)
        polys = list(merged.geoms) if hasattr(merged, "geoms") else [merged]
    except GEOSException:
        pass   # draw unmerged — cosmetic only
    return polys


def make_views(mesh, groups, name: str, out_dir: str | Path,
               cuts="auto", aux=()) -> list[Path]:
    """Write the SVG sheets; returns their paths.

    aux: tilted view normals (from aux_normals) — each gets a true
    auxiliary view sheet. cuts: "auto" (cutaways where enclosed internal
    structure shows), a list of axis names to force, or () for none.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []

    sheets = {k: (np.asarray(n, float), np.asarray(u, float), np.asarray(v, float))
              for k, (n, u, v) in VIEWS.items()}
    for i, nv in enumerate(aux):
        n, u, v = _plane_basis(nv)
        sheets[f"aux{i + 1}"] = (n, u, v)

    for vname, (n, u, v) in sheets.items():
        rm = _rotated(mesh, n, u, v)
        polys = _outline(rm)
        b = _bounds(polys)
        body = _polys_svg(polys, _FILL, _INK)
        body += _edges_svg(*_feature_edges(rm))
        if vname in _INPLANE:
            body += _inplane_holes(groups, n, u, v)
        notes, col_w, rows = _annotate_holes(groups, n, u, v, b)
        body += notes
        extra_b = max(0.0, rows * _ROW_H - (b[1][1] - b[0][1]))
        title = f"{vname} view"
        dim_b = None
        if vname.startswith("aux"):
            title += f" ⊥ ({n[0]:.2f},{n[1]:.2f},{n[2]:.2f})"
            dim_b = _aux_face_bounds(rm)   # dimension the face, not the shadow
        p = out_dir / f"{vname}.svg"
        p.write_text(_sheet(name, title, body, b,
                            extra_right=col_w + 4, extra_bottom=extra_b,
                            dim_bounds=dim_b))
        written.append(p)

    # cut-aways: for each axis pick the station whose section ENCLOSES the
    # most internal structure (interior rings) — wall clutter has many
    # loops but no rings, and makes useless sheets
    axis_views = {"x": VIEWS["side"], "y": VIEWS["front"], "z": VIEWS["top"]}
    candidates = []
    for axn, (n, u, v) in axis_views.items():
        rm = _rotated(mesh, np.asarray(n, float), np.asarray(u, float),
                      np.asarray(v, float))
        z0, z1 = rm.bounds[0][2], rm.bounds[1][2]
        best = None
        for f in np.linspace(0.15, 0.85, 10):
            zc = z0 + f * (z1 - z0)
            s = rm.section(plane_origin=[0, 0, zc], plane_normal=[0, 0, 1])
            if s is None:
                continue
            polys = _section_polys(s)
            rings = sum(len(p.interiors) for p in polys)
            if best is None or rings > best[0]:
                best = (rings, zc, polys)
        if best is None:
            continue
        rings, zc, polys = best
        forced = isinstance(cuts, (list, tuple)) and axn in cuts
        if not forced and (cuts != "auto" or rings < 2):
            continue
        candidates.append((rings, axn, rm, polys, zc))
    candidates.sort(key=lambda c: -c[0])
    for rings, axn, rm, polys, zc in candidates[:2]:
        under = _outline(rm)
        b = _bounds(under)
        body = _polys_svg(under, "none", "#b0bec5")
        body += _polys_svg(polys, "url(#hatch)", _INK)
        world = {"x": zc, "y": -zc, "z": zc}[axn]
        p = out_dir / f"cut_{axn}.svg"
        p.write_text(_sheet(name, f"cutaway at {axn} = {world:.1f}", body, b))
        written.append(p)
    return written
