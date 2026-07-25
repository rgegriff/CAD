"""`cad cavity` — recover an internal cavity as a parametric hollow.

The pipeline (pass 2 of the probe tools; see the 2026-07-24 design doc):

1. Voxelize the mesh and cap the declared big openings (--cap disks), so
   the cavity has flat inlet/outlet end faces.
2. Distance-transform the air and keep only its *core* — voxels at least
   --rmin from any wall. Small drillings (insert holes, hex-key wells)
   have no core, so the cavity can't leak out through them.
3. Flood the core from --seed; everything connected is the cavity core,
   every other core (including the outside world) is a competitor.
4. Give each competitor its boundary layer back by fair simultaneous
   dilation inside the air, so the cavity regains the wall-hugging air the
   core carve-out removed — and nothing more.
5. Export the cavity as an STL (marching cubes) — this is also the CFD
   fluid domain — then march sections along --axis. Per station the guts
   (cores, grille bars, vanes) show up as islands and notches in the
   section polygon; a shapely closing + exterior-ring pass erases them,
   recovering the *pre-guts hollow*. Each station is fitted (circle /
   rounded-rect / obround) and the fitted parameters over t are the
   parametric recipe of the chamber.

Nothing here is part-specific: seed, axis, caps and radii all arrive per
invocation.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


# ---------------------------------------------------------------------------
# voxel stage
# ---------------------------------------------------------------------------

@dataclass
class Grid:
    solid: np.ndarray      # bool, True = material (padded)
    origin: np.ndarray     # world position of voxel (0,0,0) center
    pitch: float

    def world(self, idx):
        return self.origin + np.asarray(idx, dtype=float) * self.pitch

    def index(self, pnt):
        return np.round((np.asarray(pnt, dtype=float) - self.origin) / self.pitch).astype(int)


def voxelize(mesh, pitch: float, pad: int = 3) -> Grid:
    vg = mesh.voxelized(pitch).fill()
    M = np.asarray(vg.matrix, dtype=bool)
    T = np.asarray(vg.transform)
    origin = T[:3, 3].copy()
    M = np.pad(M, pad, constant_values=False)
    origin -= pad * pitch
    return Grid(solid=M, origin=origin, pitch=pitch)


def add_cap(grid: Grid, center, normal, radius: float, thick: float | None = None):
    """Mark a disk of voxels solid: a lid over a big opening."""
    thick = thick or 1.6 * grid.pitch
    n = np.asarray(normal, dtype=float)
    n /= np.linalg.norm(n)
    c = np.asarray(center, dtype=float)
    # broadcast per-axis coordinate lines instead of a dense (N, 3) array
    ax = [
        (grid.origin[i] + np.arange(grid.solid.shape[i]) * grid.pitch - c[i])
        .reshape([-1 if j == i else 1 for j in range(3)])
        for i in range(3)
    ]
    along = ax[0] * n[0] + ax[1] * n[1] + ax[2] * n[2]
    d2 = ax[0] ** 2 + ax[1] ** 2 + ax[2] ** 2
    grid.solid |= (np.abs(along) <= thick) & (d2 - along**2 <= radius**2)


def extract_cavity(grid: Grid, seed, r_min: float, max_retries: int = 3):
    """The air region connected to `seed`, walls-to-walls, minus every
    passage narrower than 2*r_min. Returns a bool matrix like grid.solid."""
    from scipy import ndimage

    air = ~grid.solid
    edt = ndimage.distance_transform_edt(air, sampling=grid.pitch)
    seed_idx = tuple(grid.index(seed))
    if not air[seed_idx]:
        raise ValueError(f"seed {seed} is inside solid material")

    for attempt in range(max_retries):
        core = edt >= r_min
        labels, _ = ndimage.label(core)
        seed_label = labels[seed_idx]
        if seed_label == 0:
            raise ValueError(
                f"seed {seed} has no core at r_min={r_min:.2f} — "
                "it sits within r_min of a wall; move it or lower --rmin"
            )
        cavity_core = labels == seed_label
        border = np.zeros_like(cavity_core)
        border[0], border[-1] = True, True
        border[:, 0], border[:, -1] = True, True
        border[:, :, 0], border[:, :, -1] = True, True
        if not (cavity_core & border).any():
            break
        r_min *= 1.3
        print(f"cavity leaks to the outside — retrying with rmin={r_min:.2f}")
    else:
        raise ValueError("cavity still connected to the outside; add --cap "
                         "lids over the big openings or raise --rmin")

    # fair reclaim of the boundary layer: cavity and its competitors grow
    # into the remaining air one voxel per round, so neither swallows the
    # other's wall-hugging air; unclaimed dead-end air (deep inside narrow
    # drillings) stays unclaimed, which caps those holes smoothly
    other = core & ~cavity_core
    # 6-connected dilation needs ~sqrt(3) extra rounds to fill diagonal
    # clearance; iterate to stability under a cap so dead-end drill air
    # can't be climbed forever
    rounds = int(np.ceil(1.7 * r_min / grid.pitch)) + 3
    ours, theirs = cavity_core.copy(), other.copy()
    for _ in range(rounds):
        before = ours.sum()
        free = air & ~ours & ~theirs
        ours |= ndimage.binary_dilation(ours) & free
        free = air & ~ours & ~theirs
        theirs |= ndimage.binary_dilation(theirs) & free
        if ours.sum() == before:
            break
    return ours


def cavity_mesh(grid: Grid, cavity: np.ndarray):
    import trimesh
    from skimage.measure import marching_cubes

    verts, faces, _, _ = marching_cubes(cavity.astype(np.uint8), 0.5)
    verts = grid.origin + verts * grid.pitch
    m = trimesh.Trimesh(vertices=verts, faces=faces, process=True)
    trimesh.repair.fix_normals(m)
    return m


# ---------------------------------------------------------------------------
# station stage
# ---------------------------------------------------------------------------

def _plane_basis(axis, up_hint=(0, 0, 1.0)):
    a = np.asarray(axis, dtype=float)
    a /= np.linalg.norm(a)
    up = np.asarray(up_hint, dtype=float)
    if abs(up @ a) > 0.95:
        up = np.array([1.0, 0, 0])
    u = np.cross(up, a)
    u /= np.linalg.norm(u)
    v = np.cross(a, u)
    return a, u, v


def _march(mesh, axis, step, close_r, up_hint):
    """Yield (t, merged_open, filled_region) per station: the raw cavity
    cross-section and the closed pre-guts hollow it lives in."""
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union

    a, u, v = _plane_basis(axis, up_hint)
    tv = mesh.vertices @ a
    heights = np.arange(step / 2, tv.max() - tv.min(), step)
    secs = mesh.section_multiplane(
        plane_origin=a * tv.min(), plane_normal=a, heights=heights
    )
    prev_c = None
    for h, sec in zip(heights, secs):
        if sec is None:
            continue
        M = np.asarray(sec.metadata["to_3D"])
        polys = []
        for loop in sec.discrete:
            if len(loop) < 4:
                continue
            p3 = (M @ np.c_[loop, np.zeros(len(loop)), np.ones(len(loop))].T).T[:, :3]
            polys.append(Polygon(np.c_[p3 @ u, p3 @ v]))
        if not polys:
            continue
        merged = unary_union([p.buffer(0) for p in polys])
        closed = merged.buffer(close_r).buffer(-close_r)
        if closed.is_empty:
            continue
        parts = list(closed.geoms) if hasattr(closed, "geoms") else [closed]
        if prev_c is not None:
            parts.sort(key=lambda g: g.distance(Point(*prev_c)))
        else:
            parts.sort(key=lambda g: -g.area)
        region = Polygon(parts[0].exterior)          # exterior ring: islands gone
        prev_c = (region.centroid.x, region.centroid.y)
        yield float(tv.min() + h), merged, region, len(parts)


def stations(mesh, axis, step: float = 1.0, close_r: float = 1.5,
             up_hint=(0, 0, 1.0)) -> list[dict]:
    """March sections along `axis`; per station recover the pre-guts hollow
    (shapely closing seals gut notches, the exterior ring drops islands)
    and fit it. Station dicts: t, area, shape, params, center=(u, v)."""
    from .fitting import classify_loop

    out = []
    for t, _merged, region, nparts in _march(mesh, axis, step, close_r, up_hint):
        pts = np.asarray(region.exterior.coords)[:-1]
        shape, prm = classify_loop(pts)              # shared loop brain
        st = dict(t=t, area=float(region.area),
                  center=(prm["cx"], prm["cy"]), regions=nparts, shape=shape)
        if shape == "circle":
            st.update(r=prm["r"], err=prm["err"])
        else:
            st.update(w=prm["w"], h=prm["h"], corner_r=prm["corner_r"])
        out.append(st)
    # cap-grazing and tail slivers: drop end stations far smaller than the run
    if out:
        med = float(np.median([s["area"] for s in out]))
        while out and out[0]["area"] < 0.25 * med:
            out.pop(0)
        while out and out[-1]["area"] < 0.25 * med:
            out.pop()
    return out


def report_stations(sts: list[dict]) -> str:
    lines = ["  t      shape      size                      center (u, v)"]
    for s in sts:
        if s["shape"] == "circle":
            size = f"r={s['r']:5.2f} (err {s['err']:.2f})"
        else:
            size = f"{s['w']:.2f} x {s['h']:.2f} corner_r={s['corner_r']:.2f}"
        extra = f"  [+{s['regions'] - 1} more regions]" if s.get("regions", 1) > 1 else ""
        lines.append(f"  {s['t']:6.2f} {s['shape']:9s} {size:25s} "
                     f"({s['center'][0]:6.2f}, {s['center'][1]:6.2f}){extra}")
    # trends over the longest run of circle stations
    circ = [(s["t"], s["r"], s["center"][1]) for s in sts if s["shape"] == "circle"]
    if len(circ) >= 3:
        t, r, cv = map(np.array, zip(*circ))
        pr = np.polyfit(t, r, 1)
        pv = np.polyfit(t, cv, 1)
        rr = np.max(np.abs(np.polyval(pr, t) - r))
        lines.append(
            f"\ncircle span t {t[0]:.2f} -> {t[-1]:.2f}: "
            f"radius {r[0]:.2f} -> {r[-1]:.2f} "
            f"({'linear' if rr < 0.15 else 'NOT linear'}, "
            f"{pr[0]:+.3f} mm/mm, max dev {rr:.2f}); "
            f"center v drifts {cv[0]:.2f} -> {cv[-1]:.2f} ({pv[0]:+.3f} mm/mm)"
        )
    lines.append("\n# paste-ready stations: (t, shape, size..., cu, cv)")
    lines.append("STATIONS = [")
    for s in sts:
        cu, cv = s["center"]
        if s["shape"] == "circle":
            lines.append(f'    ({s["t"]:.2f}, "circle", {s["r"]:.2f}, '
                         f"{cu:.2f}, {cv:.2f}),")
        else:
            lines.append(f'    ({s["t"]:.2f}, "{s["shape"]}", {s["w"]:.2f}, '
                         f'{s["h"]:.2f}, {s["corner_r"]:.2f}, {cu:.2f}, {cv:.2f}),')
    lines.append("]")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI entry
# ---------------------------------------------------------------------------

def run(target: str, seed, axis, caps=(), pitch=0.2, r_min=1.2, close_r=1.5,
        step=1.0, center="xy", out=None, guts=False, figures=False) -> str:
    from pathlib import Path

    from .holes import load_target

    mesh = load_target(target, center=center)
    grid = voxelize(mesh, pitch)
    for c, n, r in caps:
        add_cap(grid, c, n, r)
    cav = extract_cavity(grid, seed, r_min)
    cm = cavity_mesh(grid, cav)
    vol = float(cav.sum()) * pitch**3
    if out is None:
        stem = Path(target).stem if "/" in target or target.endswith(".stl") else target
        out = f"build/{stem}_cavity.stl"
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cm.export(out)
    sts = stations(cm, axis, step=step, close_r=close_r)
    head = (f"cavity: {vol:.0f} mm3, {len(cm.faces)} faces -> {out}\n"
            f"stations along ({axis[0]:.3f},{axis[1]:.3f},{axis[2]:.3f}), "
            f"guts closed at r={close_r}\n")
    text = head + report_stations(sts)
    if guts:
        tracks = guts_tracks(cm, axis, step=step, close_r=close_r)
        text += "\n\n" + (report_figures(tracks) if figures
                          else report_guts(tracks))
    return text


# ---------------------------------------------------------------------------
# guts stage — the solids INSIDE the hollow (George's grammar: cores,
# vanes, bars are subtracted primitives; per station they are exactly
# filled_region − open_cavity)
# ---------------------------------------------------------------------------

def guts_tracks(mesh, axis, step: float = 1.0, close_r: float = 1.5,
                up_hint=(0, 0, 1.0), min_area=2.0):
    """Chain per-station gut cross-sections into tracks and classify them.

    Returns [{kind, stations: [(t, shape, prm)], ...}] where kind is a
    guess from the track's cross-sections: "core" (round, near-axis),
    "vane" (thin + wide), "bar", or "island"."""
    from .fitting import classify_loop

    raw = []
    for t, merged, region, _n in _march(mesh, axis, step, close_r, up_hint):
        solid = region.difference(merged)
        for g in getattr(solid, "geoms", [solid]):
            if g.geom_type != "Polygon" or g.area < min_area:
                continue
            if g.buffer(-0.35).is_empty:      # closing slivers along the wall
                continue
            # a gut cross-section is usually a CONNECTED complex (core +
            # bars + vane all touch). Decompose by thickness: erode 1.5 —
            # cores survive, thin webs vanish — then split the remainder.
            pieces = []
            thick = g.buffer(-1.5)
            cores = [c.buffer(1.55).intersection(g)
                     for c in getattr(thick, "geoms", [thick])
                     if not c.is_empty and c.area > 1.0]
            web = g
            for c in cores:
                web = web.difference(c)
                for cc in getattr(c, "geoms", [c]):
                    if cc.geom_type == "Polygon" and cc.area > min_area:
                        pieces.append(cc)
            for wpc in getattr(web, "geoms", [web]):
                if wpc.geom_type == "Polygon" and wpc.area > min_area:
                    pieces.append(wpc)
            for pc in pieces:
                shape, prm = classify_loop(np.asarray(pc.exterior.coords)[:-1])
                raw.append((t, shape, prm))
    raw.sort(key=lambda x: x[0])
    tracks: list[dict] = []
    active: list[dict] = []
    for t, shape, prm in raw:
        c = np.array([prm["cx"], prm["cy"]])
        active = [tr for tr in active if t - tr["stations"][-1][0] <= 2.5 * step]
        hit = None
        for tr in active:
            lc = np.array([tr["stations"][-1][2]["cx"], tr["stations"][-1][2]["cy"]])
            if np.linalg.norm(c - lc) < 3.0:
                hit = tr
                break
        if hit is None:
            hit = dict(stations=[])
            tracks.append(hit)
            active.append(hit)
        hit["stations"].append((t, shape, prm))
    tracks = [tr for tr in tracks if len(tr["stations"]) >= 3]
    for tr in tracks:
        shapes = [s for _, s, _ in tr["stations"]]
        dims = [(p.get("w", 2 * p.get("r", 0)), p.get("h", 2 * p.get("r", 0)))
                for _, _, p in tr["stations"]]
        mn = float(np.median([min(d) for d in dims]))
        mx = float(np.median([max(d) for d in dims]))
        if shapes.count("circle") > len(shapes) / 2:
            tr["kind"] = "core"
        elif mn <= 3.0 and mx / max(mn, 0.1) >= 4:
            tr["kind"] = "vane"
        elif mn <= 4.0:
            tr["kind"] = "bar"
        else:
            tr["kind"] = "island"
    return tracks


def report_figures(tracks) -> str:
    """Gut tracks as paste-ready figure declarations (--guts --figures).

    Mirror pairs fold to one master + `.mirror("u")` — the symmetry is
    stated, not duplicated."""
    from .figures import emit, fold_mirrors, parameterize

    figs = []
    for tr in tracks:
        rows = []
        for t, shape, p in tr["stations"]:
            if shape == "circle":
                rows.append(dict(t=t, r=p["r"], cu=p["cx"], cv=p["cy"]))
            else:
                rows.append(dict(t=t, w=p["w"], h=p["h"],
                                 corner_r=p["corner_r"],
                                 cu=p["cx"], cv=p["cy"]))
        figs.append(parameterize(rows))

    lines = ["guts: %d tracks as figures — build with fig.build(u, v, n); "
             "imports: from cadlib.figures import declare, const, ramp, "
             "knots, bow" % len(tracks)]
    for i, (tr, f) in enumerate(zip(tracks, fold_mirrors(figs))):
        lines.append("")
        lines.append(f"# GUT{i} kind={tr['kind']}")
        if f["mirror_of"] is not None:
            lines.append(f'GUT{i} = GUT{f["mirror_of"]}.mirror("u")')
            continue
        if "dev" in f:
            worst = max(f["dev"].values())
            lines.append(f"# mirror-folded master (pair dev {worst:.2f})")
        lines += ["# " + ln for ln in f["figure"].describe().splitlines()]
        lines.append(emit(f["figure"], f"GUT{i}"))
    return "\n".join(lines)


def report_guts(tracks) -> str:
    lines = [f"guts: {len(tracks)} tracks"]
    for i, tr in enumerate(tracks):
        st = tr["stations"]
        lines.append(f"\n# GUT{i} kind={tr['kind']}  t {st[0][0]:.2f} -> "
                     f"{st[-1][0]:.2f} ({len(st)} stations)")
        lines.append(f"GUT{i} = [")
        for t, shape, p in st:
            if shape == "circle":
                lines.append(f'    ({t:.2f}, "circle", {p["r"]:.2f}, '
                             f'{p["cx"]:.2f}, {p["cy"]:.2f}),')
            else:
                lines.append(f'    ({t:.2f}, "{shape}", {p["w"]:.2f}, {p["h"]:.2f}, '
                             f'{p["corner_r"]:.2f}, {p["cx"]:.2f}, {p["cy"]:.2f}),')
        lines.append("]")
    return "\n".join(lines)
