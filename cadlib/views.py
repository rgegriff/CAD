"""`cad views` — annotated SVG engineering views of a mesh or part.

Part of S5 (emission): the scaffold's visual dossier. Orthographic
projections (top / bottom / front / side) drawn as real line drawings —
silhouette plus projected *feature edges* (creases between camera-facing
faces), so a view shows the bore rim, grille, and windows instead of a
blob outline. Hole callouts come from the census grouped by pattern;
sheets carry overall dimensions and a 10mm scale bar. Cut-aways are
placed at the station that reveals the most *enclosed* internal structure
(interior rings), not the busiest wall clutter.

Everything is hand-rolled SVG: no rendering deps, crisp lines, text is
selectable. Distances are mm.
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

_THROUGH, _BLIND = "#1565c0", "#c62828"
_INK, _FILL, _DIM, _EDGE = "#263238", "#eceff1", "#607d8b", "#455a64"
_CHAR_W = 1.9          # ~mm per character at font-size 3.2
_ROW_H = 5.0           # label row pitch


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
    """Projected crease edges of camera-facing faces, as (n, 2, 2) segments.

    What turns a silhouette into a drawing: edges where adjacent faces
    break by more than min_angle, kept when at least one face looks at the
    camera. No occlusion test — buried edges draw too, which reads like a
    light hidden-line convention and is fine for an explanatory sheet.
    """
    ang = rm.face_adjacency_angles
    keep = ang > np.radians(min_angle)
    fa = rm.face_adjacency[keep]
    nz = rm.face_normals[:, 2]
    facing = (nz[fa[:, 0]] > 0.03) | (nz[fa[:, 1]] > 0.03)
    edges = rm.face_adjacency_edges[keep][facing]
    return rm.vertices[edges][:, :, :2]


def _edges_svg(segs):
    if not len(segs):
        return []
    d = "".join(f"M{a[0]:.2f},{-a[1]:.2f} L{b[0]:.2f},{-b[1]:.2f} "
                for a, b in segs)
    return [f'<path d="{d}" fill="none" stroke="{_EDGE}" stroke-width="0.12"/>']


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


def _annotate_holes(groups, n, u, v, bounds):
    """Circles + one leader label per pattern group, for holes ∥ the view.

    Returns (svg_parts, label_col_width, label_rows) so the sheet can size
    itself around the text instead of clipping it.
    """
    n = np.asarray(n, dtype=float)
    parts, labels = [], []
    texts = []
    lx = bounds[1][0] + 8
    ly = -bounds[1][1]
    for g in groups:
        aligned = [h for h in g.holes if abs(abs(h.axis @ n) - 1) < 0.02]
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
        x, y = max(pts, key=lambda p: p[0])
        tag = f"{len(aligned)}x " if len(aligned) > 1 else ""
        note = f" [{g.note}]" if g.note and len(aligned) > 1 else ""
        text = f"{tag}Ø{2 * g.r:.2f} {status}{note}"
        texts.append(text)
        labels.append(
            f'<line x1="{x:.2f}" y1="{-y:.2f}" x2="{lx:.2f}" y2="{ly:.2f}" '
            f'stroke="{col}" stroke-width="0.15" stroke-dasharray="1,0.7"/>'
            f'<text x="{lx + 1:.2f}" y="{ly + 1:.2f}" font-size="3.2" '
            f'fill="{col}">{text}</text>'
        )
        ly += _ROW_H
    col_w = (8 + 2 + _CHAR_W * max(map(len, texts))) if texts else 0
    return parts + labels, col_w, len(texts)


def _sheet(name, title, body, bounds, extra_right=6.0, extra_bottom=0.0):
    (x0, y0), (x1, y1) = bounds
    pad = 18
    vb = (x0 - pad, -(y1 + pad),
          (x1 - x0) + 2 * pad + extra_right,
          (y1 - y0) + 2 * pad + extra_bottom)
    dims = (
        _dim_line(x0, -(y0 - pad / 2), x1, -(y0 - pad / 2), f"{x1 - x0:.2f}")
        + _dim_line(x0 - pad / 2, -y0, x0 - pad / 2, -y1, f"{y1 - y0:.2f}")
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
        f'font-weight="bold">{name} &#8212; {title}</text>'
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
               cuts="auto") -> list[Path]:
    """Write the SVG sheets; returns their paths.

    cuts: "auto" (cutaways where enclosed internal structure shows),
    a list of axis names ("x","y","z") to force, or () for none.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []

    for vname, (n, u, v) in VIEWS.items():
        rm = _rotated(mesh, np.asarray(n, float), np.asarray(u, float),
                      np.asarray(v, float))
        polys = _outline(rm)
        b = _bounds(polys)
        body = _polys_svg(polys, _FILL, _INK)
        body += _edges_svg(_feature_edges(rm))
        notes, col_w, rows = _annotate_holes(
            groups, n, np.asarray(u, float), np.asarray(v, float), b)
        body += notes
        extra_b = max(0.0, rows * _ROW_H - (b[1][1] - b[0][1]))
        p = out_dir / f"{vname}.svg"
        p.write_text(_sheet(name, f"{vname} view", body, b,
                            extra_right=col_w + 4, extra_bottom=extra_b))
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
