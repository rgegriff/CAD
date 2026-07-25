"""Station tables → parameterized logical figures (the dead-numbers cure).

A gut/chamber station table is a polyline in PARAMETER space: each scalar
column (r, w, h, cu, cv) over t is a curve, and the same fit_polyline that
turns section chords into lines+arcs turns 20 table rows into "r falls
-0.52/mm from 10.4" — one slope and one intercept, manipulable.

parameterize() fits every column, names the figure family from the curve
signatures (cylinder / cone / teardrop / slab / wedge / loft), and returns
a Figure whose sample() regenerates stations from the CURVES — so the
figure round-trips: edit a knob, stations follow. describe() prints the
human recipe; residuals say how honest the simplification is.

declare() is the same Figure written BY HAND — a part states its guts as
`declare("teardrop", ..., w=ramp(21.6, 4.3))` instead of a 20-row table;
emit() writes that declaration from a fitted figure (paste-ready), and
Figure.build() lofts any figure into a solid, so the declaration is the
single source the geometry flows from.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .fitting import fit_polyline


@dataclass
class Curve:
    """One parameter over t, as fitted segments (the ('L'/'A') dialect)."""
    name: str
    segments: list
    residual: float
    span: tuple

    @property
    def is_constant(self):
        vals = [s[1][1] for s in self.segments] + [self.segments[-1][2][1]]
        return max(vals) - min(vals) < max(4 * self.residual, 0.15)

    @property
    def is_linear(self):
        return len(self.segments) == 1 and self.segments[0][0] == "line"

    @property
    def slope(self):
        (t0, v0), (t1, v1) = self.segments[0][1], self.segments[0][2]
        return (v1 - v0) / (t1 - t0) if t1 != t0 else 0.0

    def value(self, t):
        for s in self.segments:
            a, b = (s[1], s[2]) if s[0] == "line" else (s[1], s[3])
            if a[0] - 1e-6 <= t <= b[0] + 1e-6 or s is self.segments[-1]:
                if s[0] == "line":
                    (t0, v0), (t1, v1) = a, b
                    if t1 == t0:
                        return v0
                    return v0 + (v1 - v0) * (t - t0) / (t1 - t0)
                # arc in (t, v) space
                (cx, cy), r = s[4], s[5]
                dt = np.clip(t - cx, -r, r)
                root = np.sqrt(max(r * r - dt * dt, 0.0))
                # pick the branch nearer the arc's mid sample
                return cy + root if s[2][1] >= cy else cy - root
        return None

    def brief(self):
        v0 = self.segments[0][1][1]
        v1 = (self.segments[-1][2] if self.segments[-1][0] == "line"
              else self.segments[-1][3])[1]
        if self.is_constant:
            return f"{self.name} = {np.mean([v0, v1]):.2f} (const)"
        if self.is_linear:
            return (f"{self.name}: {v0:.2f} -> {v1:.2f} "
                    f"({self.slope:+.3f}/mm, dev {self.residual:.2f})")
        kinds = "+".join(s[0][0].upper() for s in self.segments)
        return (f"{self.name}: {v0:.2f} -> {v1:.2f} "
                f"({len(self.segments)} segs [{kinds}], dev {self.residual:.2f})")


@dataclass
class Figure:
    family: str
    section: str                    # "circle" | "roundrect"
    curves: dict = field(default_factory=dict)
    t_span: tuple = (0.0, 0.0)
    n_stations: int = 0

    def sample(self, n=None):
        """Regenerate stations from the fitted curves (the round-trip)."""
        t0, t1 = self.t_span
        ts = np.linspace(t0, t1, n or self.n_stations)
        out = []
        for t in ts:
            row = {k: c.value(t) for k, c in self.curves.items()}
            row["t"] = float(t)
            out.append(row)
        return out

    def build(self, origin=(0, 0, 0), u=(1, 0, 0), v=(0, 1, 0), n=(0, 0, 1),
              sections=None, ruled=True):
        """Loft the figure into a solid in the frame (origin, u, v, n).

        Station centers land at origin + u*cu + v*cv + n*t. The triad is
        honored as GIVEN — it may be left-handed (the gen7 fan frame is:
        stations march along -N while cv stays on +V), so v is never
        derived from n x u. Section wires lie in the (u, v) plane.
        """
        return _loft_rows(self.sample(sections), self.section,
                          origin, u, v, n, ruled, label=self.family)

    def mirror(self, axis="u"):
        """The figure reflected across the frame's u=0 (or v=0) plane."""
        col = {"u": "cu", "v": "cv"}[axis]
        curves = dict(self.curves)
        curves[col] = _negate_curve(curves[col])
        return Figure(family=self.family, section=self.section, curves=curves,
                      t_span=self.t_span, n_stations=self.n_stations)

    def describe(self):
        lines = [f"{self.family} ({self.section} sections, "
                 f"t {self.t_span[0]:.2f} -> {self.t_span[1]:.2f}, "
                 f"{self.n_stations} stations -> "
                 f"{sum(len(c.segments) for c in self.curves.values())} curve segs)"]
        lines += ["  " + c.brief() for c in self.curves.values()]
        return "\n".join(lines)


def _loft_rows(rows, section, origin, u, v, n, ruled, label="figure"):
    import cadquery as cq

    U, V, N, O = (x if isinstance(x, cq.Vector) else cq.Vector(*x)
                  for x in (u, v, n, origin))
    normal = U.cross(V)
    # loft sections must stay edge-compatible: round every corner or
    # none, decided once for the whole run of rows
    rounded = any((r.get("corner_r") or 0.0) > 0.02 for r in rows)
    wires = []
    for row in rows:
        center = (O + U * (row.get("cu") or 0.0)
                  + V * (row.get("cv") or 0.0) + N * row["t"])
        if section == "circle":
            r = row.get("r") or 0.0
            if r < 0.05:
                continue
            wires.append(cq.Wire.makeCircle(r, center, normal))
        else:
            w, h = row.get("w") or 0.0, row.get("h") or 0.0
            if w < 0.1 or h < 0.1:
                continue
            rc = max(0.0, min(row.get("corner_r") or 0.0,
                              min(w, h) / 2 - 0.05))
            if rounded:
                rc = max(rc, 0.03)
            plane = cq.Plane(origin=center, xDir=U, normal=normal)
            wp = cq.Workplane(plane).rect(w - 2 * rc, h - 2 * rc)
            wires.append(wp.offset2D(rc).val() if rounded else wp.val())
    if len(wires) < 2:
        raise ValueError(f"{label}: fewer than two buildable stations")
    return cq.Solid.makeLoft(wires, ruled)


def build_chain(figs, origin=(0, 0, 0), u=(1, 0, 0), v=(0, 1, 0),
                n=(0, 0, 1), ruled=True):
    """ONE loft through several figures abutting along t (a duct: bell
    -> outlet ramp).

    Circle sections promote to roundrect rows (w=h=2r, corner_r=r) so
    every wire stays edge-compatible, and duplicate stations at the
    joins collapse. Separately-built lofts that merely kiss at a joint
    leave OCCT boolean junk when unioned (a non-watertight export was
    how this surfaced) — a single loft has no seam at all.
    """
    rows = []
    for fig in figs:
        for row in fig.sample():
            if fig.section == "circle":
                r = row.get("r") or 0.0
                row = dict(row, w=2 * r, h=2 * r, corner_r=r)
            if rows and abs(row["t"] - rows[-1]["t"]) < 1e-6:
                continue
            rows.append(row)
    return _loft_rows(rows, "roundrect", origin, u, v, n, ruled,
                      label="chain(%s)" % "+".join(f.family for f in figs))


def _negate_curve(c: Curve) -> Curve:
    segs = []
    for s in c.segments:
        if s[0] == "line":
            segs.append(("line", (s[1][0], -s[1][1]), (s[2][0], -s[2][1])))
        else:
            segs.append(("arc", (s[1][0], -s[1][1]), (s[2][0], -s[2][1]),
                         (s[3][0], -s[3][1]), (s[4][0], -s[4][1]), s[5],
                         -s[6] if len(s) > 6 else 0.0))
    return Curve(c.name, segs, c.residual, c.span)


def fold_mirrors(figs, tol=0.3, n=21):
    """Symmetry folding: find u-mirror pairs among figures.

    Returns one entry per input figure, in order:
        {"figure": Figure, "mirror_of": None}         — a single (unchanged)
        {"figure": master, "mirror_of": None, "dev"}  — a pair's master,
            refit from the two tracks' AVERAGED samples (the mirror
            constraint improves both arms)
        {"figure": master.mirror("u"), "mirror_of": i} — the folded twin
    Pairs must share section and span, agree within tol (cu negated),
    and actually live off-axis — two cu≈0 tracks are duplicates, not
    mirrors.
    """
    out = [{"figure": f, "mirror_of": None} for f in figs]
    used = set()
    for i in range(len(figs)):
        if i in used:
            continue
        for j in range(i + 1, len(figs)):
            if j in used:
                continue
            a, b = figs[i], figs[j]
            if (a.section != b.section
                    or abs(a.t_span[0] - b.t_span[0]) > 1.0
                    or abs(a.t_span[1] - b.t_span[1]) > 1.0):
                continue
            t0 = max(a.t_span[0], b.t_span[0])
            t1 = min(a.t_span[1], b.t_span[1])
            if t1 <= t0:
                continue
            ts = np.linspace(t0, t1, n)
            cols = sorted(set(a.curves) & set(b.curves))
            devs = {}
            for col in cols:
                av = np.array([a.curves[col].value(t) for t in ts])
                bv = np.array([b.curves[col].value(t) for t in ts])
                if col == "cu":
                    bv = -bv
                devs[col] = float(np.mean(np.abs(av - bv)))
            if max(devs.values()) > tol:
                continue
            off_axis = np.mean([abs(a.curves["cu"].value(t)) for t in ts])
            if off_axis < 2 * tol:
                continue
            rows = []
            for t in ts:
                row = {"t": float(t)}
                for col in cols:
                    av = a.curves[col].value(t)
                    bv = b.curves[col].value(t)
                    row[col] = (av - bv) / 2 if col == "cu" else (av + bv) / 2
                rows.append(row)
            master = parameterize(rows)
            master.n_stations = max(a.n_stations, b.n_stations)
            out[i] = {"figure": master, "mirror_of": None, "dev": devs}
            out[j] = {"figure": master.mirror("u"), "mirror_of": i}
            used.update((i, j))
            break
    return out


def const(v):
    """A column that holds one value across the figure's span."""
    return ("const", float(v))


def ramp(v0, v1):
    """A column that runs linearly v0 -> v1 across the figure's span."""
    return ("ramp", float(v0), float(v1))


def knots(*pts):
    """A column as a polyline through (t, v) breakpoints."""
    if len(pts) < 2:
        raise ValueError("knots wants at least two (t, v) points")
    return ("knots", tuple((float(t), float(v)) for t, v in pts))


def bow(p0, pm, p1):
    """A column as one arc through three (t, v) points."""
    (ax, ay), (bx, by), (cx, cy) = p0, pm, p1
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-9:
        raise ValueError("bow points are collinear — use knots")
    aa, bb, cc = ax * ax + ay * ay, bx * bx + by * by, cx * cx + cy * cy
    ux = (aa * (by - cy) + bb * (cy - ay) + cc * (ay - by)) / d
    uy = (aa * (cx - bx) + bb * (ax - cx) + cc * (bx - ax)) / d
    r = float(np.hypot(ax - ux, ay - uy))
    a0 = np.degrees(np.arctan2(ay - uy, ax - ux))
    a1 = np.degrees(np.arctan2(cy - uy, cx - ux))
    return ("bow", (tuple(map(float, p0)), tuple(map(float, pm)),
                    tuple(map(float, p1))), (float(ux), float(uy)), r,
            float(a1 - a0))


def _spec_segments(spec, t0, t1):
    """One column spec (or a chained list of them) -> fit-dialect segments."""
    if isinstance(spec, (list,)):
        return [s for piece in spec for s in _spec_segments(piece, t0, t1)]
    if isinstance(spec, (int, float)):
        spec = const(spec)
    kind = spec[0]
    if kind == "const":
        return [("line", (t0, spec[1]), (t1, spec[1]))]
    if kind == "ramp":
        return [("line", (t0, spec[1]), (t1, spec[2]))]
    if kind == "knots":
        pts = spec[1]
        return [("line", pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    if kind == "bow":
        (p0, pm, p1), center, r, sweep = spec[1], spec[2], spec[3], spec[4]
        return [("arc", p0, pm, p1, center, r, sweep)]
    raise ValueError(f"unknown column spec {spec!r}")


def declare(family, *, section, t, stations=0, **columns) -> Figure:
    """A Figure stated by hand: the part-source form of a station table.

    section is "circle" (needs r) or "roundrect" (needs w, h; corner_r,
    cu, cv default to 0). Column specs: const / ramp / knots / bow, a bare
    number (const), or a list of pieces chained in t order.
    """
    t0, t1 = float(t[0]), float(t[1])
    need = ("r",) if section == "circle" else ("w", "h")
    for name in need:
        if name not in columns:
            raise ValueError(f"{section} figure needs a {name!r} column")
    cols = dict(columns)
    for name in ("cu", "cv") + (() if section == "circle" else ("corner_r",)):
        cols.setdefault(name, const(0.0))
    curves = {name: Curve(name, _spec_segments(spec, t0, t1), 0.0, (t0, t1))
              for name, spec in cols.items()}
    return Figure(family=family, section=section, curves=curves,
                  t_span=(t0, t1),
                  n_stations=stations or max(2, int(round(abs(t1 - t0))) + 1))


def _fit_column(name, ts, vs, tol):
    pts = np.c_[ts, vs]
    segs = fit_polyline(pts, tol=tol, r_max=500.0)
    resid = 0.0
    c = Curve(name, segs, 0.0, (float(ts[0]), float(ts[-1])))
    resid = float(max(abs(c.value(t) - v) for t, v in zip(ts, vs)))
    c.residual = resid
    return c


def parameterize(stations, tol=0.2) -> Figure:
    """A station table (dicts or cavity/guts tuples) -> a Figure."""
    rows = []
    for s in stations:
        if isinstance(s, dict):
            rows.append(s)
        elif s[1] == "circle":
            rows.append(dict(t=s[0], r=s[2], cu=s[3], cv=s[4]))
        else:
            rows.append(dict(t=s[0], w=s[2], h=s[3], corner_r=s[4],
                             cu=s[5], cv=s[6]))
    ts = np.array([r["t"] for r in rows])
    circle = sum(1 for r in rows if "r" in r and r.get("r")) > len(rows) / 2
    cols = ("r", "cu", "cv") if circle else ("w", "h", "corner_r", "cu", "cv")
    curves = {}
    for name in cols:
        # a circle row inside a roundrect track IS a roundrect: w=h=2r,
        # corner_r=r (0.0 here once cost a loft: one sharp 4-edge wire
        # among rounded ones and OCCT gives up)
        vs = np.array([r.get(name) if r.get(name) is not None
                       else (2 * r.get("r", 0) if name in ("w", "h")
                             else r.get("r", 0) if name == "corner_r"
                             else 0.0)
                       for r in rows], dtype=float)
        curves[name] = _fit_column(name, ts, vs, tol)

    if circle:
        r = curves["r"]
        if r.is_constant:
            family = "cylinder"
        elif r.is_linear:
            family = "cone"
        else:
            family = "teardrop" if abs(r.slope) < 2 else "ogive"
    else:
        w, h = curves["w"], curves["h"]
        thin = min(np.mean([s[1][1] for s in h.segments]),
                   np.mean([s[1][1] for s in w.segments])) < 3.5
        if w.is_constant and h.is_constant:
            family = "slab" if thin else "prism"
        elif thin:
            family = "swept vane" if (w.is_linear or h.is_linear) else "sculpted vane"
        else:
            family = "wedge loft"
    drifting = not (curves["cu"].is_constant and curves["cv"].is_constant)
    if drifting:
        family += " on drifting path"
    return Figure(family=family, section="circle" if circle else "roundrect",
                  curves=curves, t_span=(float(ts[0]), float(ts[-1])),
                  n_stations=len(rows))


def _emit_curve(c: Curve):
    """One fitted curve -> its declaration expression + honesty comment."""
    ends = [c.segments[0][1][1]] + [
        (s[2] if s[0] == "line" else s[3])[1] for s in c.segments]
    if c.is_constant:
        dev = max(c.residual, (max(ends) - min(ends)) / 2)
        return f"const({np.mean(ends):.2f})", dev
    pieces, run = [], []
    for s in c.segments:
        if s[0] == "line":
            if not run:
                run.append(s[1])
            run.append(s[2])
        else:
            if run:
                pieces.append(("knots", run))
                run = []
            pieces.append(("bow", (s[1], s[2], s[3])))
    if run:
        pieces.append(("knots", run))
    exprs = []
    for kind, data in pieces:
        if kind == "knots" and len(data) == 2 and len(pieces) == 1:
            exprs.append(f"ramp({data[0][1]:.2f}, {data[1][1]:.2f})")
        elif kind == "knots":
            pts = ", ".join(f"({t:.2f}, {v:.2f})" for t, v in data)
            exprs.append(f"knots({pts})")
        else:
            pts = ", ".join(f"({t:.3f}, {v:.3f})" for t, v in data)
            exprs.append(f"bow({pts})")
    expr = exprs[0] if len(exprs) == 1 else "[" + ", ".join(exprs) + "]"
    return expr, c.residual


def emit(fig: Figure, name: str) -> str:
    """A fitted figure as paste-ready part source (the declare() form)."""
    order = [k for k in ("r", "w", "h", "corner_r", "cu", "cv")
             if k in fig.curves]
    lines = [f"{name} = declare(",
             f'    "{fig.family}", section="{fig.section}",',
             f"    t=({fig.t_span[0]:.2f}, {fig.t_span[1]:.2f}), "
             f"stations={fig.n_stations},"]
    for k in order:
        expr, dev = _emit_curve(fig.curves[k])
        note = f"  # dev {dev:.2f}" if dev >= 0.01 else ""
        lines.append(f"    {k}={expr},{note}")
    lines.append(")")
    return "\n".join(lines)
