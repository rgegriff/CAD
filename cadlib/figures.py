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

    def describe(self):
        lines = [f"{self.family} ({self.section} sections, "
                 f"t {self.t_span[0]:.2f} -> {self.t_span[1]:.2f}, "
                 f"{self.n_stations} stations -> "
                 f"{sum(len(c.segments) for c in self.curves.values())} curve segs)"]
        lines += ["  " + c.brief() for c in self.curves.values()]
        return "\n".join(lines)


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
        vs = np.array([r.get(name) if r.get(name) is not None
                       else (2 * r.get("r", 0) if name in ("w", "h") else 0.0)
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
