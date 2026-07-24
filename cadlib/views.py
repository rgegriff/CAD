"""`cad views` — annotated SVG engineering views of a mesh or part.

Part of S5 (emission): the scaffold's visual dossier. Orthographic
projections (top / front / side) with hole annotations from the census and
pattern grouping, overall dimensions, and — when the part has internal
structure — hatched cut-away sections through the principal mid-planes.
Simple parts get two or three outline views; ducted parts get cutaways.

Everything is hand-rolled SVG: no rendering deps, crisp lines, text is
selectable. Distances are mm; each sheet carries a 10mm scale bar.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

# view name -> (normal, u basis, v basis): looking along -normal, u right, v up
VIEWS = {
    "top":   ((0, 0, 1),  (1, 0, 0), (0, 1, 0)),
    "front": ((0, -1, 0), (1, 0, 0), (0, 0, 1)),
    "side":  ((1, 0, 0),  (0, 1, 0), (0, 0, 1)),
}

_THROUGH, _BLIND = "#1565c0", "#c62828"
_INK, _FILL, _DIM = "#263238", "#eceff1", "#607d8b"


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


def _dim_line(x0, y0, x1, y1, text, off=6.0):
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
    """Circles + one leader label per pattern group, for holes ∥ the view."""
    n = np.asarray(n, dtype=float)
    parts, labels = [], []
    lx = bounds[1][0] + 8   # label column right of the part
    ly = -bounds[1][1]
    for g in groups:
        aligned = [h for h in g.holes if abs(abs(h.axis @ n) - 1) < 0.02]
        if not aligned:
            continue
        col = _THROUGH if aligned[0].status == "THROUGH" else _BLIND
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
        labels.append(
            f'<line x1="{x:.2f}" y1="{-y:.2f}" x2="{lx:.2f}" y2="{ly:.2f}" '
            f'stroke="{col}" stroke-width="0.15" stroke-dasharray="1,0.7"/>'
            f'<text x="{lx + 1:.2f}" y="{ly + 1:.2f}" font-size="3.2" '
            f'fill="{col}">{tag}&#216;{2 * g.r:.2f} {aligned[0].status}{note}</text>'
        )
        ly += 6
    return parts + labels


def _sheet(name, title, body, bounds):
    (x0, y0), (x1, y1) = bounds
    pad = 18
    vb = (x0 - pad, -(y1 + pad), (x1 - x0) + 2 * pad + 34, (y1 - y0) + 2 * pad)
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


def make_views(mesh, groups, name: str, out_dir: str | Path,
               cuts="auto") -> list[Path]:
    """Write the SVG sheets; returns their paths.

    cuts: "auto" (cutaway per principal mid-plane that reveals internal
    loops), list of axis names ("x","y","z"), or () for none.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []

    for vname, (n, u, v) in VIEWS.items():
        rm = _rotated(mesh, np.asarray(n, float), np.asarray(u, float),
                      np.asarray(v, float))
        polys = _outline(rm)
        b = (np.vstack([np.asarray(p.exterior.coords) for p in polys]).min(0),
             np.vstack([np.asarray(p.exterior.coords) for p in polys]).max(0))
        body = _polys_svg(polys, _FILL, _INK)
        body += _annotate_holes(groups, n, np.asarray(u, float),
                                np.asarray(v, float), b)
        p = out_dir / f"{vname}.svg"
        p.write_text(_sheet(name, f"{vname} view", body, b))
        written.append(p)

    axis_names = {"x": ("side", VIEWS["side"]), "y": ("front", VIEWS["front"]),
                  "z": ("top", VIEWS["top"])}
    chosen = []
    for axn, (vname, (n, u, v)) in axis_names.items():
        rm = _rotated(mesh, np.asarray(n, float), np.asarray(u, float),
                      np.asarray(v, float))
        z0, z1 = rm.bounds[0][2], rm.bounds[1][2]
        # cut where the part is most interesting, not at the blind mid-plane:
        # scan interior stations and keep the one revealing the most loops
        best = None
        for f in np.linspace(0.15, 0.85, 8):
            s = rm.section(plane_origin=[0, 0, z0 + f * (z1 - z0)],
                           plane_normal=[0, 0, 1])
            if s is None:
                continue
            nloops = len(s.discrete)
            if best is None or nloops > best[0]:
                best = (nloops, z0 + f * (z1 - z0), s)
        if best is None:
            continue
        _, zmid, sec = best
        planar, T = sec.to_2D()
        # to_2D's frame is arbitrary in-plane; map rings back through T into
        # the rotated-mesh frame, where (x, y) IS this view's (u, v)
        from shapely.errors import GEOSException
        from shapely.geometry import Polygon
        from shapely.validation import make_valid

        def _back(ring):
            q = np.c_[ring, np.zeros(len(ring)), np.ones(len(ring))] @ np.asarray(T).T
            return q[:, :2]

        polys = []
        for poly in planar.polygons_full:
            raw = Polygon(
                _back(np.asarray(poly.exterior.coords)),
                [_back(np.asarray(i.coords)) for i in poly.interiors],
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
        loops = sum(1 + len(p.interiors) for p in polys)
        if cuts == "auto" and loops < 3:
            continue
        if isinstance(cuts, (list, tuple)) and axn not in cuts:
            continue
        chosen.append((loops, axn, vname, rm, polys, zmid))
    chosen.sort(reverse=True)
    for loops, axn, vname, rm, polys, zmid in chosen[:2]:
        # planar frame of to_2D may be rotated; reproject section verts directly
        under = _outline(rm)
        b = (np.vstack([np.asarray(p.exterior.coords) for p in under]).min(0),
             np.vstack([np.asarray(p.exterior.coords) for p in under]).max(0))
        body = _polys_svg(under, "none", "#b0bec5")
        body += _polys_svg(polys, "url(#hatch)", _INK)
        world = {"x": zmid, "y": -zmid, "z": zmid}[axn]
        p = out_dir / f"cut_{axn}.svg"
        p.write_text(_sheet(name, f"cutaway at {axn} = {world:.1f}", body, b))
        written.append(p)
    return written
