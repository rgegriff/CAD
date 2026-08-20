"""Hero Me Gen7 Universal Base V2 — parametric replica from functional parts.

Instead of treating the kit STL as an opaque triangle soup (the
herome_base_biqu_microprobe approach), this rebuilds the base as a union of
separately-modeled functional components, all exact B-rep solids:

    master body   side-silhouette prism (tilted fan face, bottom, stepped back)
    wings         outboard column extensions to x = +-20.82
    fan bell      converging intake cone behind the Ø37.7 fan opening; its
                  axis tilts 20 deg off horizontal and drifts downward
    outlet        lofted mouth aiming the accelerated air at the nozzle
    arch          vaulted cavity over the hotend between the rear columns
    shelf         thin swept vane splitting bell flow from the outlet channels
    core          bullet fairing behind the fan hub, pierced by two hex-key
                  wells aimed at the hotend heatsink's mounting screws
    grille        one center blade (fan-guard bar flaring down into the duct
                  splitter, heatsink arch up its back) + the horizontal bar
    features      Gen7 "universal" mounting holes/slots/windows, top block
                  counterbores, bottom insert holes

Every dimension was measured off the kit STL by section-fitting: slice the
mesh with trimesh, fit circles to hole loops, simplify wall polylines to
vertices. Organic blends are approximated with ruled lofts through measured
stations; mounting interfaces are exact. Surface deviation vs the kit STL:
half the surface within 0.01mm, 95% within ~1.1mm, worst ~2.8mm (all in the
sculpted duct interior); volume within 2.3%.

World frame matches cadlib.reference center="xy" for the kit STL: bottom face
at z=24.92, part centered in x and y — so poses tuned against the STL carry
over unchanged.

References:
    references/herome_gen7_universal_base_v2.stl
        HMG7.2 Universal Base V2 from the Hero Me Gen7 Release 4 kit
        (https://www.printables.com/model/258606 by mediaman)

Preview:
    1. Start the viewer:  cad viewer start
    2. `python -m parts.herome_gen7_base_replica`
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cadquery as cq

REFERENCES = ["references/herome_gen7_universal_base_v2.stl"]

# ---------------------------------------------------------------------------
# The fan frame. The 40x40 fan plate leans back 20 deg, so most front-of-part
# features live in "fan coordinates": u across the plate (= world x), v up the
# plate, d along the plate normal (d grows toward the viewer standing in
# front; the face sits at d = FACE_D, material behind it at smaller d).
# ---------------------------------------------------------------------------
TILT = math.radians(20.0)
_C, _S = math.cos(TILT), math.sin(TILT)
FACE_D = 32.91

N = cq.Vector(0, -_C, _S)   # fan plate normal (out of the face)
U = cq.Vector(1, 0, 0)      # in-plane, across
V = cq.Vector(0, _S, _C)    # in-plane, up the tilted plate


def _fan(u: float, v: float, d: float = FACE_D) -> cq.Vector:
    """Fan-frame point -> world point."""
    return cq.Vector(u, v * _S - d * _C, v * _C + d * _S)


def _fan_plane(v: float, t: float) -> cq.Plane:
    """A workplane parallel to the fan face, t mm behind it, centered at v."""
    return cq.Plane(origin=_fan(0, v, FACE_D - t), xDir=U, normal=N)


# ---------------------------------------------------------------------------
# Measured profile tables (mm). (y, z) unless noted.
# ---------------------------------------------------------------------------

# Side silhouette of the whole body, extruded x -20..20. Front slant is the
# fan plate; the stepped back-right is the top block over the rear columns.
MASTER = [
    (-22.93, 24.92), (21.10, 24.92), (25.61, 28.53),   # bottom + rear chamfer
    (25.61, 51.02), (10.30, 51.02),                    # rear face, column top
    (4.10, 54.44), (2.13, 58.09), (2.13, 63.44),       # top-block back steps
    (-11.93, 63.44), (-25.61, 25.86),                  # top face, fan slant
]

# Outboard wing profile (y, z), extruded x 20..20.82 (mirrored).
WING = [(15.16, 24.92), (21.10, 24.92), (25.61, 28.53), (25.61, 51.02), (15.16, 51.02)]

# Arch cavity profile at x=+-11, used across the whole span between columns.
# Cut AFTER the guts are unioned in, so its front boundary must hug them:
# up the shelf's top surface (+0.2 margin), around the core's back, then the
# vault ceiling to the block corner and down the stepped back-of-block face.
# The boundary deliberately stops at the ceiling — the airspace above/front
# of it belongs to the fan bore (the "apex" arc measured at x=11 is the bore
# rim, and extruding it full-width cut arms into the block flanks). The
# channel air under the shelf and the arch floor belong to the outlet loft.
ARCH = [
    (2.10, 37.00),                                       # mouth ceiling
    (0.90, 37.55), (-1.19, 37.98), (-3.07, 38.35), (-5.90, 39.46),
    (-7.90, 40.40),                                      # shelf top +0.2
    (-8.30, 43.50), (-9.10, 47.00),                      # core back +0.3
    (-6.57, 49.77),                                      # vault ceiling
    (-5.48, 48.71), (-4.72, 47.86), (-3.15, 47.30), (-1.61, 47.73),
    (1.00, 48.93), (2.11, 49.22),                        # top-block corner
    (2.11, 56.29), (1.86, 56.62), (-1.09, 56.64), (-1.69, 57.61),
    (-1.69, 66.0), (26.0, 66.0), (26.0, 37.00),
]

# Deeper center pocket: at |x| < 8.8 the block's back face sits further
# forward (y=-0.91 wall stepping to y=-1.69 above z=55.6).
POCKET = [
    (-0.91, 48.90), (-0.91, 55.02), (-1.69, 55.62), (-1.69, 66.0),
    (26.0, 66.0), (26.0, 48.90),
]

# Column inner-wall clearance (x, z), extruded along y: bounds every rear
# cut. The kit's inner face is NOT one x — it varies with y (measured at
# z=35.32 and y=23): the bay reaches x=13.50 through the side-bore band, so
# the y=11.66 bores open into it at 13.58 (cad holes: THROUGH); the column
# juts inboard to 12.42 only in a chamfered strip behind y=21.41. An earlier
# revision read that 12.42 rear strip as the face of the whole band and
# grew "fins" that blocked the bores — which is why the top cap wouldn't
# mount. The clip carries the 13.50 face; the y-dependent exceptions below
# are carved OUT of the cutter so their material survives.
COLS = [
    (13.50, 24.70), (13.50, 52.00), (13.00, 52.00), (13.00, 56.00),
    (12.35, 56.00), (12.35, 66.0),
]
# Rear relief strip (x, z): face 12.42 between the 45deg chamfers, only
# behind y=REAR_RELIEF_Y0.
_REAR_RELIEF = [(13.50, 28.72), (12.42, 29.80), (12.42, 47.14), (13.50, 48.22)]
REAR_RELIEF_Y0 = 21.41
# Ahead of the bores the kit wall actually thickens toward the duct (inner
# face ~10.5, the bell outer wall). Modeling that belongs with the duct;
# for now the band keeps its previous 12.42 face so this fix only opens
# the bore band, without carving new material out of the wall.
WALL_BAND_Y1 = 9.59

def _cols_profile(half):
    return half + [(-x, z) for x, z in reversed(half)]

# Splitter rib silhouette at x=0: fan face down the front, arch curve over the
# heatsink at the back. This is also the exact center cross-section wall.
RIB = [
    (-25.61, 25.86), (-11.93, 63.44), (-1.69, 63.44), (-1.69, 55.62),
    (-0.96, 55.02), (-0.96, 49.13), (-1.24, 48.72), (-1.25, 45.39),
    (-1.38, 45.00), (-2.22, 43.57), (-3.25, 41.13), (-3.76, 39.08),
    (-3.98, 35.91), (-3.76, 33.81), (-3.25, 31.75), (-2.44, 29.79),
    (-1.69, 28.40), (-1.25, 27.39), (-1.20, 24.92), (-22.93, 24.92),
]

# Shelf vane cross-section (y, z), extruded x -17..17: upper edge front->back,
# then lower edge back->front. ~1.3 thick, spiraling from the bell wall down
# to the outlet-mouth ceiling. Runs long at the back on purpose — the arch
# sphere trims its trailing edge to the measured arc.
SHELF = [
    (-18.70, 45.30), (-15.00, 44.00), (-9.25, 41.06), (-5.90, 39.26),
    (-3.07, 38.15), (-1.19, 37.78), (3.00, 37.05),
    (3.00, 35.95), (-0.61, 36.54), (-2.80, 36.84), (-5.40, 37.71),
    (-8.48, 39.26), (-13.96, 42.17), (-16.07, 43.12), (-18.70, 44.10),
]

# Center tail web behind the hub (y, z box, x half-width tapers): the kit
# fills the pocket between the fairing and the arch sculpt with an
# onion-shaped web (see plan slices at z=31..43: rounded tip at y=-2.3,
# z=43). Runs long at both ends on purpose — the hub swallows the front
# edge and the arch ball sculpts the trailing edge, like the shelf.
WEB_PROFILE = [(-9.5, 26.4), (-9.5, 49.0), (1.0, 49.0), (1.0, 26.4)]
WEB_PLAN = [(-9.5, 4.7), (-4.5, 4.7), (-2.0, 1.8), (1.0, 0.9)]   # (y, x width)
WEB_ZTAPER = [(26.0, 4.7), (43.0, 4.7), (49.0, 0.84)]            # (z, x width)

# Foot plan taper (y, x width): the splitter foot is ~2mm wide where it
# rises off the bell floor, flaring to the full 4.71 at its trailing edge.
FOOT_PLAN = [(-22.0, 2.0), (-12.0, 3.5), (-3.0, 4.71), (1.0, 4.71)]

# Bell stations (t behind face, radius, v of center): the intake converges
# and its axis droops toward the nozzle.
BELL = [
    (-1.0, 19.50, 35.72), (0.0, 18.90, 35.72), (1.9, 17.85, 35.72),
    (3.9, 16.65, 35.65), (5.9, 15.49, 35.33), (6.9, 14.94, 35.03),
    (8.9, 13.92, 34.36), (12.9, 12.21, 33.58),
]

# Core fairing stations behind the hub (t, radius, v of center):
# a teardrop — round at the hub, tapering to a tail by ~10mm back so the
# two channels can converge under it toward the outlet.
CORE = [
    (-0.3, 9.40, 35.72), (3.0, 9.00, 35.55), (5.5, 8.30, 35.10),
    (8.0, 6.30, 34.60), (10.0, 3.80, 34.10), (11.5, 1.20, 33.80),
]

# Grille bars (t, v of center, thickness): they flare as they sweep back.
BAR_H = [(-0.3, 35.71, 0.82), (6.9, 35.28, 1.19), (12.9, 34.40, 1.19)]
BAR_V = [(-0.3, 35.72, 0.82), (6.9, 35.03, 2.30), (12.9, 33.58, 2.54)]


@dataclass
class Params:
    # Fan opening + its M3 heat-set holes (32mm square pattern, in fan frame).
    bore_r: float = 18.87
    fan_hole_u: float = 16.0
    fan_hole_v: tuple = (19.539, 51.539)

    # Kit-standard M3 heat-set insert hole: Ø4.10 -> Ø4.64 entry chamfer over
    # 0.78mm, ~6.3mm usable depth.
    insert_r: float = 2.06
    insert_depth: float = 6.3
    chamfer_w: float = 0.27
    chamfer_h: float = 0.78

    # Hub wells: two Ø3 hex-key access holes straight through the fairing,
    # drilled horizontally (along +y, NOT the fan normal) and aimed across
    # the arch at the screws that mount the hotend heatsink.
    hub_well_x: float = 7.0
    hub_well_z: float = 46.97
    hub_well_r: float = 1.49
    # Radius of the organic blend where the grille bars meet the hub fairing
    # (and each other). Applied per-station in 2D — see _hub.
    hub_blend: float = 2.5

    # Outlet mouth (vertical plane y=+2.2): rounded rect aiming at the nozzle.
    outlet_y: float = 2.2
    outlet_w: float = 26.84
    outlet_z: tuple = (26.3, 36.6)
    outlet_fillet: float = 2.5

    # Rear "universal" mount interfaces.
    back_hole_x: float = 16.0
    back_hole_z: tuple = (31.62, 44.07)
    wing_hole_y: float = 18.109
    wing_hole_z: tuple = (29.02, 47.017)
    # Cross-slot: 5 x 10 rounded rect (NOT an obround — cad profiles fits the
    # kit's corners at r~1.03, where a Ø5 slot end would read r=2.5).
    slot_center: tuple = (17.71, 38.02)   # (y, z), long axis along z
    slot_size: tuple = (5.0, 10.0)        # (width y, length z)
    slot_corner_r: float = 1.0
    window1_y: tuple = (-14.0, -7.8)      # side windows through x 17.45..20
    window2_y: tuple = (8.15, 15.16)
    window_top: float = 48.0
    window_fillet: float = 1.3            # kit top-corner rounds (measured 1.30-1.32)
    # M3 holes in the inner wall behind each window (probe/sensor mounts).
    side1_holes: tuple = ((-10.893, 28.52), (-10.894, 35.32))
    side2_holes: tuple = ((11.658, 28.52), (11.658, 35.32), (11.661, 42.12))

    # Top block: M4-ish counterbored screws.
    top_hole: tuple = (15.0, -3.925)
    top_bore_r: float = 2.06
    top_bore_bottom: float = 51.3
    top_csk: tuple = (60.2, 3.1)          # cone from (z, r) up to the top face

    # Bottom-face insert holes (skirt mount).
    bottom_hole: tuple = (11.0, -16.593)

    # Arch sculpting sphere (y, z, r), measured by circle-fitting the rib's
    # trailing arc at x=0 (residual 0.11) and confirmed against the shelf's
    # trailing tips at x=5/8/11 (within 0.2): the kit shapes the back of the
    # shelf, rib, and grille with one spherical cut centered on the midplane.
    arch_sphere: tuple = (11.68, 36.40, 15.65)

    # Ball-capped drills: airway-facing insert holes carry their own sleeve
    # of material (hole radius + this wall) for their full depth, ending in
    # a matching hemispherical ball. Wherever they emerge into the fan path
    # they present only smooth cylinder/sphere surfaces, and the insert has
    # at least this much material radially and beyond the hole end.
    min_external_wall: float = 1.3
    # Fillet rolled along the seam where the side boss meets the bell wall.
    # Off by default: the seam crosses the bell/outlet patch boundary and
    # OCCT's fillet gives up on the fragmented curve (tried down to r=0.35).
    # The boss's own round-over provides the smoothing that matters; the
    # concave root seam self-fillets at print time (~nozzle radius).
    boss_blend: float = 0.0


# ---------------------------------------------------------------------------
# Small builders
# ---------------------------------------------------------------------------

def _prism_yz(pts, x0: float, x1: float) -> cq.Workplane:
    """Extrude a (y, z) polygon from x0 to x1."""
    wp = cq.Workplane("YZ", origin=(x0, 0, 0)).polyline(pts).close()
    return wp.extrude(x1 - x0)


def _insert_hole(p: Params, pnt: cq.Vector, direction: cq.Vector,
                 r=None, depth=None) -> list[cq.Solid]:
    """Kit-style insert hole: bore + entry-chamfer cone, from pnt inward."""
    r = r or p.insert_r
    depth = depth or p.insert_depth
    d = direction.normalized()
    return [
        cq.Solid.makeCylinder(r, depth, pnt - d * 0.3, d),
        cq.Solid.makeCone(r + p.chamfer_w, r, p.chamfer_h, pnt - d * 0.01, d),
    ]


def _loft_circles(stations) -> cq.Solid:
    """Ruled loft through circles in planes parallel to the fan face."""
    wires = [
        cq.Wire.makeCircle(r, _fan(0, v, FACE_D - t), N) for t, r, v in stations
    ]
    return cq.Solid.makeLoft(wires, True)


def _loft_bar(stations, horizontal: bool) -> cq.Solid:
    """Ruled loft of grille-bar rectangles swept back through the bell."""
    wires = []
    for t, vc, w in stations:
        wp = cq.Workplane(_fan_plane(vc, t))
        wp = wp.rect(38.0, w) if horizontal else wp.rect(w, 40.0)
        wires.append(wp.val())
    return cq.Solid.makeLoft(wires, True)


# ---------------------------------------------------------------------------
# Components
# ---------------------------------------------------------------------------

def _body(p: Params) -> cq.Workplane:
    """Master silhouette prism plus the outboard wings."""
    body = _prism_yz(MASTER, -20, 20)
    body = body.union(_prism_yz(WING, 20, 20.82))
    body = body.union(_prism_yz(WING, -20, -20.82))
    return body


def _wall_keeps() -> list[cq.Workplane]:
    """y-dependent inner-face exceptions (see COLS): material carved OUT of
    the arch cutter here survives on the part. Both hands, ready to cut.

    Shared with _arch_cut_pieces so its "these pieces union to exactly
    _arch_cut" invariant holds — cut distributes over union."""
    rear = (
        cq.Workplane("XZ", origin=(0, 26.0, 0))
        .polyline(_REAR_RELIEF).close()
        .extrude(26.0 - REAR_RELIEF_Y0)
    )
    front = (
        cq.Workplane("XY")
        .box(13.50 - 12.42, WALL_BAND_Y1 - 2.10, 51.02 - 27.6, centered=False)
        .translate((12.42, 2.10, 27.6))
    )
    return [k for keep in (rear, front) for k in (keep, keep.mirror("YZ"))]


def _arch_solids(p: Params) -> tuple[dict, cq.Workplane, cq.Workplane]:
    """The arch cut's raw volumes plus the clip and blade that bound them."""
    solids = {
        "vault": _prism_yz(ARCH, -13.5, 13.5),
        "bay": _prism_yz([(2.10, 24.7), (26, 24.7), (26, 51.02), (2.10, 51.02)],
                         -13.5, 13.5),
        "pocket": _prism_yz(POCKET, -8.81, 8.81),
    }
    sy, sz, sr = p.arch_sphere
    # full ball — makeSphere's default angles give only the upper hemisphere,
    # which left an equator-plane scar and an unscooped tongue at the mouth
    solids["sphere"] = cq.Workplane(
        obj=cq.Solid.makeSphere(sr, cq.Vector(0, sy, sz), angleDegrees1=-90))
    # clip carries the 13.50 face everywhere; the y-dependent exceptions are
    # carved out of the finished cutter instead (see COLS and _wall_keeps)
    clip = cq.Workplane("XZ").polyline(_cols_profile(COLS)).close().extrude(60, both=True)
    blade = _prism_yz(RIB, -0.42, 0.42)
    return solids, clip, blade


def _arch_cut(p: Params) -> cq.Workplane:
    """Vaulted hotend cavity + open bay between the rear columns.

    Cut after the guts, so the splitter blade — the one part that crosses
    the cavity, arching over the heatsink — is excepted from the cut.
    """
    solids, clip, blade = _arch_solids(p)
    # the ball is kept out of the blade boolean entirely: the rib's back arc
    # IS the fitted sphere circle, so ball-vs-blade is a tangent contact that
    # nulls OCCT out. The ball also never overlaps the blade by more than the
    # arc fit residual (~0.1), so skipping its blade exception only shaves
    # slivers the kit's own sculpt shaves too.
    ball = solids["sphere"]
    prisms = None
    for name, s in solids.items():
        if name == "sphere":
            continue
        prisms = s if prisms is None else prisms.union(s)
    # the tail web is excepted like the blade — the vault's front boundary
    # hugs the old core back and would chop it — but NOT from the ball, so
    # the sculpt still shapes the web's trailing edge
    cut = prisms.intersect(clip).cut(blade).cut(_web(p)) \
        .union(ball.intersect(clip))
    for keep in _wall_keeps():
        cut = cut.cut(keep)
    # the ARCH profile's front boundary is measured near the centerline; the
    # full-width extrusion juts "arms" into bell territory at high |x|. They
    # only ever cut air the bell already removed, but trimming them keeps
    # this component honest about what it actually removes.
    return cut.cut(cq.Workplane(obj=_bell(p)))


def _arch_cut_pieces(p: Params) -> dict[str, cq.Workplane]:
    """Each arch-cut volume clipped/trimmed on its own, for colored preview.
    Intersect and cut distribute over union, so these pieces union to
    exactly _arch_cut (the ball skips the blade exception there too)."""
    solids, clip, blade = _arch_solids(p)
    bell = cq.Workplane(obj=_bell(p))
    out = {}
    for name, s in solids.items():
        piece = s.intersect(clip)
        if name != "sphere":
            piece = piece.cut(blade).cut(_web(p))
        for keep in _wall_keeps():
            piece = piece.cut(keep)
        out[f"arch_cut.{name}"] = piece.cut(bell)
    return out


def _windows_and_slot(p: Params) -> list[cq.Workplane]:
    """Side windows through the outer walls + the obround cross-slot."""
    cuts = []
    for y0, y1 in (p.window1_y, p.window2_y):
        for x0, x1 in ((17.45, 20.5), (-20.5, -17.45)):
            w = (
                _prism_yz([(y0, 24.7), (y1, 24.7), (y1, p.window_top), (y0, p.window_top)],
                          x0, x1)
                .edges("|X and >Z")
                .fillet(p.window_fillet)
            )
            cuts.append(w)
    sy, sz = p.slot_center
    sw, sl = p.slot_size
    slot = (
        cq.Workplane("YZ", origin=(12.0, 0, 0))
        .center(sy, sz)
        .rect(sw - 2 * p.slot_corner_r, sl - 2 * p.slot_corner_r)
        .offset2D(p.slot_corner_r)
        .extrude(9.2)
    )
    cuts += [slot, slot.mirror("YZ")]
    return cuts


def _bell(p: Params) -> cq.Solid:
    return _loft_circles(BELL)


def _outlet(p: Params) -> cq.Solid:
    """Loft from the bell's last station to the mouth over the nozzle."""
    t, r, v = BELL[-1]
    start = cq.Wire.makeCircle(r, _fan(0, v, FACE_D - t), N)
    z0, z1 = p.outlet_z
    h = z1 - z0
    mouth = (
        cq.Workplane("XZ", origin=(0, p.outlet_y, (z0 + z1) / 2))
        .rect(p.outlet_w - 2 * p.outlet_fillet, h - 2 * p.outlet_fillet)
        .offset2D(p.outlet_fillet)
        .val()
    )
    return cq.Solid.makeLoft([start, mouth], True)


def _shelf(p: Params) -> cq.Workplane:
    return _prism_yz(SHELF, -17.0, 17.0)


def _core(p: Params) -> cq.Solid:
    return _loft_circles(CORE)


def _tabval(table, t: float, col: int) -> float:
    """Linear interpolation down a station table's column at t."""
    lo = table[0]
    for hi in table[1:]:
        if t <= hi[0] or hi is table[-1]:
            f = (t - lo[0]) / (hi[0] - lo[0])
            return lo[col] + max(0.0, min(1.0, f)) * (hi[col] - lo[col])
        lo = hi
    return table[-1][col]


def _hub(p: Params) -> cq.Solid:
    """Core fairing + both fan-guard bars as ONE loft of blended profiles.

    The kit sculpts organic blends where the bars meet the hub fairing and
    each other; a 3D seam fillet on the unioned lofts is hopeless (OCCT
    gives up on the 52 seam edges crossing the ruled-loft patch rings), so
    the blend happens per station in 2D instead: each fan-plane profile is
    (core circle ∪ spine rect ∪ crossbar rect) closed with an offset
    out/in pass, which rounds every concave corner with r = hub_blend and
    leaves convex corners untouched. Lofting the rounded profiles yields
    the blended cluster in one robust solid.
    """
    ts = sorted({row[0] for row in CORE} | {row[0] for row in BAR_V})
    wires = []
    for t in ts:
        plane = _fan_plane(0.0, t)
        slab = None
        pieces = [
            (0.0, _tabval(BAR_V, t, 1), _tabval(BAR_V, t, 2), 40.0, False),
            (0.0, _tabval(BAR_H, t, 1), 38.0, _tabval(BAR_H, t, 2), False),
        ]
        if t <= CORE[-1][0]:
            pieces.append((0.0, _tabval(CORE, t, 2), 0, _tabval(CORE, t, 1), True))
        for u0, v0, a, b, circ in pieces:
            wp = cq.Workplane(plane).center(u0, v0)
            wp = wp.circle(b) if circ else wp.rect(a, b)
            piece = wp.extrude(0.2)
            slab = piece if slab is None else slab.union(piece)
        origin = _fan(0, 0, FACE_D - t)
        base = [f for f in slab.val().Faces()
                if abs(f.normalAt().normalized().dot(N)) > 0.99
                and abs((f.Center() - origin).dot(N)) < 0.01]
        wire = base[0].outerWire()
        if p.hub_blend:
            wire = wire.offset2D(p.hub_blend, "arc")[0]
            wire = wire.offset2D(-p.hub_blend, "arc")[0]
        wires.append(wire)
    return cq.Solid.makeLoft(wires, True)


def _grille(p: Params) -> cq.Workplane:
    """The duct-splitter blade — the part of the center cross that lives
    below the hub cluster.

    The blade's outline (fan face down the front, heatsink arch up the
    back) is the RIB silhouette at minimum width, flaring downward into
    the 4.7mm duct-splitting foot: a union of width solids (union =
    pointwise max of widths), with the downward flare intersected against
    the silhouette prism to marry the outline to the taper. The bar
    lofts that used to live here (BAR_V spine, BAR_H crossbar) moved into
    _hub so their seams against the core fairing get the 2D blend.
    """
    thin = _prism_yz(RIB, -0.42, 0.42)              # blade at minimum width

    # downward flare: full 4.71 width up to z=34, tapered away by z=40,
    # as a z-loft of oversized slabs clipped to the blade silhouette
    slabs = [
        cq.Workplane("XY", origin=(0, -10, z)).rect(w, 44).val()
        for z, w in ((24.8, 4.71), (34.0, 4.71), (40.0, 0.84))
    ]
    foot = _prism_yz(RIB, -2.355, 2.355).intersect(
        cq.Workplane(obj=cq.Solid.makeLoft(slabs, True)))
    foot = foot.intersect(cq.Workplane(obj=_loft_xz_widths(FOOT_PLAN)))

    return thin.union(foot)


def _loft_xz_widths(stations) -> cq.Solid:
    """Loft of tall x-width gates along y: (y, width) stations become
    rect(width, 46) wires in XZ planes — intersect to taper a solid's
    x extent as a function of y."""
    wires = [
        cq.Workplane("XZ", origin=(0, y, 37.0)).rect(w, 46.0).val()
        for y, w in stations
    ]
    return cq.Solid.makeLoft(wires, True)


def _web(p: Params) -> cq.Workplane:
    """Center tail web between the hub and the arch sculpt (the kit's
    onion): a yz box prism tapered in x by both height and depth gates.
    The arch cut excepts it (like the blade) so the vault's core-hugging
    front boundary doesn't chop it; the ball still sculpts its tail."""
    web = _prism_yz(WEB_PROFILE, -2.35, 2.35)
    zslabs = [
        cq.Workplane("XY", origin=(0, -4.0, z)).rect(w, 30.0).val()
        for z, w in WEB_ZTAPER
    ]
    web = web.intersect(cq.Workplane(obj=cq.Solid.makeLoft(zslabs, True)))
    return web.intersect(cq.Workplane(obj=_loft_xz_widths(WEB_PLAN)))


def _ball_capped_specs(p: Params) -> list[tuple]:
    """(entry point, direction, depth) of every ball-capped drill — the
    insert holes that head toward the airway. Shared by _ball_capped_drills
    (which adds their sleeves) and _holes (which cuts their bores), so the
    two can never drift apart."""
    specs = []
    bx, by = p.bottom_hole
    for sx in (1, -1):
        specs.append((cq.Vector(sx * bx, by, 24.92),
                      cq.Vector(0, 0, 1), p.insert_depth))
        for y, z in p.side1_holes:
            specs.append((cq.Vector(sx * 17.45, y, z),
                          cq.Vector(-sx, 0, 0), 6.6))
    return specs


def _capsule(p: Params, pnt: cq.Vector, d: cq.Vector, depth: float) -> cq.Shape:
    """One ball-capped drill sleeve: hole_r + min_external_wall from the
    entry face, closed by a hemispherical ball retracted so its tip sits
    exactly min_external_wall past the hole end; sleeve and ball join
    tangentially at the equator."""
    R = p.insert_r + p.min_external_wall
    end = pnt + d * (depth - 0.3)              # bores start 0.3 proud of pnt
    center = end - d * (R - p.min_external_wall)       # ball tip = end + wall
    sleeve = cq.Solid.makeCylinder(
        R, (end - pnt).Length - (R - p.min_external_wall), pnt, d)
    return sleeve.fuse(cq.Solid.makeSphere(R, center, d, 0, 90))


def _ball_capped_drills(p: Params) -> list:
    """Sleeves for the drills that actually break toward the airway: the
    bottom skirt inserts (tips flush with the channel floor) and the z=35.32
    side pair (through the bell wall). The z=28.52 side holes end deep in
    native wall — the bell sits at |x|~6.2 there — so they get no sleeve;
    their bores are still cut with the rest in _holes."""
    out = []
    bx, by = p.bottom_hole
    y, z = p.side1_holes[1]
    for sx in (1, -1):
        out.append(_capsule(
            p, cq.Vector(sx * bx, by, 24.92), cq.Vector(0, 0, 1), p.insert_depth))
        out.append(_capsule(
            p, cq.Vector(sx * 17.45, y, z), cq.Vector(-sx, 0, 0), 6.6))
    return out


def _holes(p: Params) -> list[cq.Solid]:
    """Every drilled feature, cut after all unions."""
    cuts: list[cq.Solid] = []

    # fan-corner inserts (along the fan normal)
    for su in (1, -1):
        for v in p.fan_hole_v:
            cuts += _insert_hole(p, _fan(su * p.fan_hole_u, v, FACE_D), -N)
        # hub wells: clean through the fairing and out into the arch, so a
        # hex key can reach the heatsink mounting screws behind
        cuts.append(cq.Solid.makeCylinder(
            p.hub_well_r, 24.0,
            cq.Vector(su * p.hub_well_x, -19.0, p.hub_well_z),
            cq.Vector(0, 1, 0)))

    # rear-face inserts (along -y)
    for sx in (1, -1):
        for z in p.back_hole_z:
            cuts += _insert_hole(
                p, cq.Vector(sx * p.back_hole_x, 25.61, z), cq.Vector(0, -1, 0))

    # wing through-holes (along -x, mirrored). Depth must clear the column
    # inner face at 13.50 from the 20.82 entry (+0.3 bore start offset):
    # 7.4 left a 0.22 web that made them BLIND — the kit runs them through.
    for sx in (1, -1):
        for z in p.wing_hole_z:
            cuts += _insert_hole(
                p, cq.Vector(sx * 20.82, p.wing_hole_y, z),
                cq.Vector(-sx, 0, 0), depth=7.9)

    # rear-window probe/sensor mounts (side2; the airway-facing side1 pair
    # is drilled below with the ball-capped set). 3.65 deep so the bores end
    # 0.6 clear of the 13.5 inner-wall face ahead of the wing stop — the kit
    # drills them through, leaving them open-ended into the arch.
    for sx in (1, -1):
        for y, z in p.side2_holes:
            cuts += _insert_hole(p, cq.Vector(sx * 17.45, y, z),
                                 cq.Vector(-sx, 0, 0), depth=3.65)

    # ball-capped drills: bores through the sleeves _ball_capped_drills added
    for pnt, d, depth in _ball_capped_specs(p):
        cuts += _insert_hole(p, pnt, d, depth=depth)

    # top-block counterbored screws
    xh, yh = p.top_hole
    zc, rc = p.top_csk
    for sx in (1, -1):
        cuts.append(cq.Solid.makeCylinder(
            p.top_bore_r, 63.6 - p.top_bore_bottom,
            cq.Vector(sx * xh, yh, p.top_bore_bottom), cq.Vector(0, 0, 1)))
        cuts.append(cq.Solid.makeCone(
            p.top_bore_r, rc, 63.44 - zc, cq.Vector(sx * xh, yh, zc), cq.Vector(0, 0, 1)))
        # square off the cone's poke above the face
        cuts.append(cq.Solid.makeCylinder(
            rc, 1.0, cq.Vector(sx * xh, yh, 63.43), cq.Vector(0, 0, 1)))

    return cuts


def components(p: Params | None = None) -> dict:
    """Each functional component on its own, for previewing the decomposition."""
    p = p or Params()
    return {
        "body": _body(p),
        **_arch_cut_pieces(p),
        "windows_and_slot": _windows_and_slot(p),
        "bell": cq.Workplane(obj=_bell(p)),
        "outlet": cq.Workplane(obj=_outlet(p)),
        "shelf": _shelf(p),
        "hub": cq.Workplane(obj=_hub(p)),
        "web": _web(p),
        "grille": _grille(p),
        "ball_capped_drills": _ball_capped_drills(p),
    }


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()

    solid = _body(p)

    # carve the airway the guts live inside
    for cut in (_bell(p), _outlet(p)):
        solid = solid.cut(cut)

    # put the flow-guiding guts back in, clipped to the outer envelope
    envelope = _body(p)
    for add in (_shelf(p), _hub(p), _web(p), _grille(p), *_ball_capped_drills(p)):
        if not isinstance(add, cq.Workplane):
            add = cq.Workplane(obj=add)
        solid = solid.union(add.intersect(envelope))

    # sculpt the exposed ball bosses into the bell wall: the union leaves a
    # sharp closed seam curve where each capsule pierces the duct; rolling a
    # fillet along it blends them like the kit's soft lumps. Only the z=35.32
    # pair breaks the surface — the other balls are buried, seamless.
    if p.boss_blend:
        for sx in (1, -1):
            seam = solid.edges(cq.selectors.BoxSelector(
                (sx * 9.0, -14.5, 31.0), (sx * 14.5, -7.0, 39.5)))
            if seam.vals():
                solid = seam.fillet(p.boss_blend)

    # structural + access cavities cut last, so they trim the guts too:
    # the crossbar tips sweep through the side windows, and the blade would
    # otherwise leave a fin in the vault pocket
    for cut in (_arch_cut(p), *_windows_and_slot(p)):
        solid = solid.cut(cut)

    # drill everything last so holes pierce the added parts too
    for cut in _holes(p):
        solid = solid.cut(cut)

    return solid


def show():
    """Preview the replica over the kit STL (translucent)."""
    from cadlib import preview, reference

    ref = reference.load_reference(REFERENCES[0], center="xy")
    preview.show(build(), ref, alphas=[1.0, 0.3])


if __name__ == "__main__":
    show()
