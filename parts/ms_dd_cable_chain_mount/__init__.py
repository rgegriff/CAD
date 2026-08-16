"""ms_dd_cable_chain_mount — parametric replica of the MS-DD cable-chain
extruder mount (references/ms_dd_cable_chain_extruder.stl).

Clips onto the Ender 3 X-gantry V-wheel barrel nuts (two Ø8.0 snap arches,
40 mm apart, wrapping past half-circle — that's the click) and carries the
extruder cable harness up a swept C-channel to a drag-chain anchor at the
top. Rebuilt as a union of functional components, all exact B-rep solids:

    spine       gantry bar (y -12..0) + right column web + gusset blends,
                one measured x-z silhouette extruded
    web_front   the y>0 half of the column, filled up to the S-wall's
                underside so the channel's left wall is solid to the sweep
    s_wall      the swept front wall: foot on the gantry bar (y -4..0),
                a 21.7deg-pitch climb, head band at y 8..12 topping out at
                z 116.4 — the C-channel mouth rotates front->up as it rises
    arm         curved beam from column top to the chain pocket (y +-12)
    bed         raised cable bed strip (|y| < 6) down the channel center;
                the four zip-tie tunnels pass UNDER it, mouths recessed
                into its flanks, so ties lash the harness to the bed
    back_rim    channel back wall (y -12..-8) following the arm, obround
                lower lobe out to x 33.2
    pocket      chain-anchor: two side plates (1.64 thick, inner faces at
                y +-10.36) ending in a r5.9 clevis lobe around the pin
                sockets, plus one tall snug ridge per side (faces y +-8.0,
                left edge an r6.15 arc about the clevis axis clearing the
                link's O12 pivot wheels). The end link's tapered pins snap
                into the conical clevis holes — their inner-face funnels
                are the lead-in — and the 16.0 slot grips its body; an M3
                through the sockets is the belt-and-braces option
    ziptie tunnels  4x 3.0x2.0 rotated-rect channels through the arm at
                measured stations, mouths sweeping smoothly out of the
                floor as wide scoops (3-wire lofts)

Frame matches cadlib.reference center="xy" for the STL: gantry bar bottom
at z=53.07, part centered in x and y — poses tuned against the reference
carry over unchanged.

Reference:
    references/ms_dd_cable_chain_extruder.stl
        "MS-DD-Cable-Chain-Extruder v19" — Cable management with drag chain
        for Micro Swiss DD (https://www.printables.com/model/256682)

Preview:  cad show ms_dd_cable_chain_mount
Verify:   cad verify ms_dd_cable_chain_mount
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import cadquery as cq

REFERENCES = ["references/ms_dd_cable_chain_extruder.stl"]

# Surface deviation vs the reference STL: nothing beyond ~0.8 anywhere
# outside George's deliberate remix zones (8mm bar) and one documented
# divergence (ridge left edges keep the wheel-clearance arc the ref
# violates). Residue is scoop-flank loft resolution and edge-round deltas.
# Interfaces are exact and executable (`cad verify`, 11 checks): arches,
# wheel keep-outs, clevis sockets, tie tunnels, and the seated chain link
# at mid-swing with zero interference (free from -15 to +75 deg).

# ---------------------------------------------------------------------------
# MEASURED FACTS (generated — regenerate with `cad scaffold`, edit names only)
# ---------------------------------------------------------------------------

# (axis, u, v, bore_r, t0, t1, status, segments) — cad holes census of the
# reference. The pair is the clevis M3: one through each side plate, conical
# (census read the printed hole's draft), wide side toward the pocket.
HOLES = [
    ("Y", 7.001, 137.953, 1.82, -11.90, -10.40, "THROUGH",
     (("taper", 1.40, 2.26, -11.90, -10.40),)),  # clevis_m3_back
    ("Y", 7.000, 137.955, 1.80, 10.40, 12.00, "THROUGH",
     (("taper", 2.26, 1.34, 10.40, 12.00),)),  # clevis_m3_front
]

# Census record only — NOT replayed by build(). slots 0-3 are the zip-tie
# tunnels (really rotated rects, see ZIPTIES below, measured off the y=0
# section loops); slot4/slot5 are artifacts of the open C-channel and the
# pocket/boss gap, not features.
SLOTS = [
    ("Y", 21.144, 116.070, 3.82, 3.62, 2.75, -4.00, 3.80, "THROUGH"),  # ziptie s0
    ("Y", 17.644, 122.132, 3.82, 3.62, 2.75, -4.00, 3.80, "THROUGH"),  # ziptie s1
    ("Y", 23.717, 109.016, 3.43, 2.75, 2.00, -3.60, 3.80, "THROUGH"),  # ziptie s2
    ("Y", 12.266, 128.314, 3.09, 3.57, 2.42, -3.40, 3.80, "THROUGH"),  # ziptie s3
    ("Z", 28.133, -6.001, 12.73, 12.00, 8.85, 66.07, 74.07, "THROUGH"),  # channel void (artifact)
    ("Z", 12.957, 10.000, 9.92, 4.00, 4.01, 137.07, 139.07, "BLIND"),  # boss/wall gap (artifact)
]

_AXES = {"X": cq.Vector(1, 0, 0), "Y": cq.Vector(0, 1, 0), "Z": cq.Vector(0, 0, 1)}
_UV = {"X": ((0, 1, 0), (0, 0, 1)), "Y": ((1, 0, 0), (0, 0, 1)), "Z": ((1, 0, 0), (0, 1, 0))}


# ---------------------------------------------------------------------------
# Measured profile tables (mm), from `cad profile ... --cq`. ("L", x, y) is a
# line to a point, ("A", mx, my, ex, ey) an arc through mid to end.
# ---------------------------------------------------------------------------

# Right-column web + gusset, x-z, extruded y -12..0 together with the gantry
# bar (the bar's own outline is built parametrically in _spine_profile so the
# arches stay driven). This is the part right of the bar top edge.
# (y=-10 section)

# The swept front wall, y-z at x=30, extruded x 22.10..34.86. Foot sits on
# the bar top (y -4..0), diagonal climbs at dz/dy = 2.52, head band y 8..12
# crowns at z 116.4 (= the channel's covered "tunnel" stretch).
S_WALL = [
    ("L", 11.94, 116.10), ("A", 9.90, 116.50, 8.00, 113.96), ("L", 7.89, 106.25),
    ("A", 7.42, 103.51, 6.57, 100.86), ("L", -2.86, 77.10), ("A", -3.82, 72.70, -4.00, 68.19),
    ("L", -3.97, 61.20), ("L", -0.02, 61.20),
    ("L", 0.04, 71.85), ("A", 0.49, 74.99, 1.43, 78.01), ("L", 10.77, 101.48),
    ("A", 11.45, 104.20, 11.99, 108.66),
]
S_WALL_START = (11.99, 108.66)

# Open-channel floor path, column top -> pocket saddle tip, chorded fine
# for the wall-base ramp lofts (smooth rise of the floor into the walls).
FLOOR_PATH = [
    (24.90, 112.50), (23.85, 114.66), (22.60, 117.00), (21.30, 119.30),
    (20.00, 121.50), (18.39, 124.29), (17.20, 126.20), (15.96, 127.72),
    (14.30, 129.30), (12.66, 130.30), (10.57, 131.21),
]

# Raised cable bed, x-z, extruded |y| < bed_hw: the y=0 channel-center floor
# (tip saddle down to the column), closed back along the arm's wide floor.
BED = [
    ("L", 12.66, 130.30), ("A", 15.96, 127.72, 18.39, 124.29), ("L", 23.85, 114.66),
    ("A", 25.73, 108.80, 26.05, 106.00), ("L", 22.05, 106.19),
    ("A", 21.21, 110.46, 19.46, 114.44), ("L", 13.99, 123.83),
    ("A", 11.89, 126.03, 9.20, 127.46),
]
BED_START = (10.57, 131.21)

# Channel back wall, x-z, y -12..-8: outer boundary sweeps from the web top
# around the arm to the pocket; inner edge hugs the arm floor (overlap is
# unioned away).
BACK_RIM = [
    ("L", 26.72, 105.02), ("L", 33.12, 111.51), ("L", 33.15, 112.30),
    ("A", 30.76, 118.76, 27.35, 124.76), ("A", 24.23, 130.14, 20.11, 134.80),
    ("L", 17.34, 136.82), ("L", 12.50, 128.50), ("L", 15.50, 124.50),
    ("L", 19.46, 114.44), ("A", 21.27, 110.24, 22.09, 105.74),
    ("L", 22.20, 104.20),
]
BACK_RIM_START = (26.05, 103.95)

# Pocket side plate, x-z, mirrored at y +-(10.36..12.00): clevis lobe wraps
# the M3 hole, top edge slants up to z 143.9, right edge drops to the wedge.
PLATE = [
    ("L", 17.66, 126.36), ("L", 17.58, 139.77), ("L", 16.95, 140.46),
    ("L", 16.54, 140.76), ("L", 16.57, 140.86), ("L", 8.12, 143.87),
    ("L", 6.17, 143.87), ("A", 1.05, 138.58, 4.95, 132.32), ("L", 8.84, 130.82),
    ("L", 10.03, 129.72), ("L", 9.21, 127.45),
    ("A", 12.24, 125.75, 14.47, 123.07),
]
PLATE_START = (17.98, 125.01)

# Front wedge, x-z, y +8..12: the short wall climbing from the s_wall head
# to the pocket's front plate.
WEDGE = [
    ("A", 22.69, 116.94, 21.91, 118.19), ("L", 17.98, 125.01),
    ("L", 17.34, 126.13), ("L", 15.94, 130.45), ("L", 19.20, 115.00),
]
WEDGE_START = (23.95, 116.22)

# Back plate, x-z, y -12..-10.36: unlike the front it has no free right
# edge — it rounds over at x~16 and merges into the back rim's arcs.
# (y=-11 section; closure chords run inside the solid.)
BACK_PLATE = [
    ("L", 9.69, 129.08), ("A", 9.37, 130.29, 8.39, 131.06), ("L", 4.39, 132.58),
    ("A", 1.33, 139.87, 8.19, 143.91), ("L", 15.09, 141.35),
    ("A", 15.94, 140.23, 15.95, 138.81), ("A", 16.67, 137.24, 18.14, 136.31),
    ("L", 19.50, 133.50), ("L", 13.30, 127.00),
]
BACK_PLATE_START = (9.20, 127.46)

# Pocket snug ridge, y +-(8.00..10.36): ONE tall ridge per side (ray
# heatmap; there is no boss/groove). The 16.0 slot between the ridges grips
# the end link's body. Lofted between a wall-face profile and a slimmer
# tip profile: the right edge and top draft inward, giving the rounded
# plan-corner the reference shows. The left edge is an arc about the
# clevis axis — swept clearance for the link's O12 pivot wheels. Left of
# the ridge the pocket is wide (20.72) nearly from the floor — the knuckle
# zone, where the link's pins click into the conical clevis holes.
RIDGE_WALL = [
    ("L", 10.90, 131.55), ("A", 12.34, 134.80, 13.19, 138.30),
    ("L", 13.39, 138.96), ("A", 13.48, 139.80, 12.93, 140.43),
    ("L", 12.28, 141.56), ("L", 12.46, 142.27), ("L", 14.73, 141.53),
    ("A", 15.70, 140.76, 16.04, 139.56), ("L", 17.55, 137.60),
    ("L", 17.85, 131.00), ("L", 17.90, 128.30),
]
# right side + top measured off the y=9.4 section (the corner bulges to
# x17.9). Left edge DIVERGES from the reference on purpose: the ref's chord
# there dips inside the link wheel's swing circle (its wheels must be rim-
# relieved); we keep the r6.15 clearance arc so the seated-link ClearReq
# holds with cablechain_link_v4 as modeled.
RIDGE_MID = [
    ("L", 10.90, 131.55), ("A", 12.34, 134.80, 13.19, 138.30),
    ("L", 13.52, 139.50), ("A", 13.32, 140.13, 12.82, 140.58),
    ("L", 12.23, 141.65), ("L", 12.45, 142.26), ("L", 16.52, 140.71),
    ("A", 17.64, 139.97, 17.83, 139.39), ("L", 17.88, 133.00),
    ("L", 17.90, 129.50), ("L", 17.90, 128.30),
]
# BACK-side wall/mid profiles: the reference's back corner is cut back and
# rounded (right edge ~15.5-16 vs the front's 17.9 bulge — assembly relief,
# same asymmetry as the plates) and merges into the rim below z~138.
RIDGE_WALL_B = [
    ("L", 10.90, 131.55), ("A", 12.34, 134.80, 13.19, 138.30),
    ("L", 13.39, 138.96), ("A", 13.48, 139.80, 12.93, 140.43),
    ("L", 12.28, 141.56), ("L", 12.46, 142.27), ("L", 15.09, 141.35),
    ("A", 15.94, 140.23, 15.95, 138.81), ("L", 16.67, 137.20),
    ("L", 17.85, 131.00), ("L", 17.90, 128.30),
]
RIDGE_MID_B = [
    ("L", 10.90, 131.55), ("A", 12.34, 134.80, 13.19, 138.30),
    ("L", 13.52, 139.51), ("A", 13.32, 140.13, 12.82, 140.58),
    ("L", 12.23, 141.65), ("L", 12.45, 142.26), ("L", 15.27, 141.22),
    ("A", 16.02, 139.77, 15.59, 138.15), ("L", 15.48, 137.85),
    ("L", 17.60, 131.50), ("L", 17.90, 128.30),
]
RIDGE_TIP = [
    ("L", 10.90, 131.55), ("A", 12.34, 134.80, 13.19, 138.30),
    ("L", 13.35, 138.90), ("A", 13.42, 139.55, 12.95, 140.10),
    ("L", 12.40, 140.90), ("L", 12.60, 141.50), ("L", 14.50, 140.85),
    ("A", 15.50, 140.15, 15.95, 139.10), ("L", 16.50, 137.30),
    ("L", 17.15, 131.00), ("L", 17.25, 128.30),
]
RIDGE_START = (11.20, 127.70)

# Zip-tie tunnels: (cx, cz, long-axis angle deg in x-z). Long axis runs
# along the arm; the 2.0 side crosses it. Measured off the y=0 loops.
ZIPTIES = [
    (23.71, 109.01, 106.0),  # s2, lowest
    (20.90, 115.93, 120.0),  # s0
    (17.41, 121.99, 120.0),  # s1
    (12.27, 128.32, 155.0),  # s3, at the pocket saddle
]


@dataclass
class Params:
    # -- gantry clip: two arches snap over the V-wheel barrel nuts. Wrap
    #    past 180deg is the retention; drop barrel_r 0.05-0.1 to tighten. --
    barrel_r: float = 4.0        # Ø8.0 barrel nut ~ O8 rod (census 92%)
    wheel_r: float = 12.4        # V-wheel Ø24.4 + margin: swept-disc keep-out
    wheel_y: tuple = (-4.3, 0.5)  # wheel band freed by the 8mm bar remix
    barrel_z: float = 55.05      # barrel center above bar bottom plane
    barrel_x: tuple = (-26.87, 13.13)   # centers; 40.00 apart = wheel pitch
    bar_z0: float = 53.07        # bar bottom (reference frame, keep)
    bar_z1: float = 62.07        # bar top
    bar_x0: float = -34.86       # left end (45deg chamfered)
    bar_y: tuple = (-12.0, -4.5)  # bar straddles the wheel line, back half
    # -- column / channel --
    web_x: tuple = (22.10, 26.15)   # channel left wall faces
    wall_x: tuple = (22.10, 34.86)  # swept front wall span
    bed_hw: float = 6.0             # cable bed half-width
    # -- chain anchor pocket --
    plate_t: float = 1.64        # side plate thickness
    plate_y_in: float = 10.36    # plate inner faces (knuckle-zone gap 20.72)
    snug_hw: float = 8.0         # ridge faces; 16.0 slot grips the link body
    m3_x: float = 7.0            # clevis pin sockets: the link's knuckle
    m3_z: float = 137.95         # pins snap into the conical holes here
    # -- zip-tie tunnels --
    zt_long: float = 3.0         # tunnel width along the arm
    zt_short: float = 2.0        # tunnel height across it
    zt_hw: float = 4.2           # tunnel half-length (mouths at |y|=4)
    zt_mouth: float = 1.3        # mouth recess shift toward the floor


# ---------------------------------------------------------------------------
# Builders
# ---------------------------------------------------------------------------


def _path(wp: cq.Workplane, moves) -> cq.Workplane:
    for m in moves:
        if m[0] == "L":
            wp = wp.lineTo(m[1], m[2])
        else:
            wp = wp.threePointArc((m[1], m[2]), (m[3], m[4]))
    return wp.close()


def _prism_xz(start, moves, y0: float, y1: float) -> cq.Workplane:
    """x-z profile extruded from y0 toward y1 (XZ plane normal is -y)."""
    wp = cq.Workplane("XZ", origin=(0, max(y0, y1), 0)).moveTo(*start)
    return _path(wp, moves).extrude(abs(y1 - y0))


def _spine_profile(p: Params) -> list:
    """Gantry bar + web + gusset x-z outline (y -12..0 prism). The arch
    mouths carry the measured lead-in lips (throat a touch under Ø8 —
    the click). Offsets are the y=-10 recipe relative to each arch center."""
    bx0, bx1 = p.barrel_x
    zc = p.barrel_z
    z0, z1 = p.bar_z0, p.bar_z1
    moves = [
        # bottom edge, left end -> left arch (lip, throat, barrel wrap)
        ("L", bx0 - 4.00, z0 + 0.06),
        ("A", bx0 - 3.73, z0 + 0.62, bx0 - 3.92, z0 + 1.23),
        ("A", bx0 - 3.98, z0 + 2.35, bx0 - 3.72, z0 + 3.44),
        ("A", bx0 + 1.51, zc + 3.71, bx0 + 3.76, z0 + 0.41),
        ("L", bx0 + 4.13, z0 + 0.01),
        # bottom edge -> right arch
        ("L", bx1 - 3.99, z0 + 0.06),
        ("A", bx1 - 3.73, z0 + 0.62, bx1 - 3.92, z0 + 1.23),
        ("A", bx1 + 0.42, zc + 3.99, bx1 + 3.76, z0 + 0.41),
        ("A", bx1 + 4.16, z0 - 0.01, bx1 + 4.76, z0 + 0.00),
        ("L", 21.86, z0),
        # right end wrap-up into the web outer face
        ("A", 24.27, 55.29, 25.96, 58.08), ("L", 26.14, 59.41),
        ("L", 26.21, 104.13),
        # close across the web top (arm overlaps), down the web inner face
        ("L", 22.14, 101.96), ("L", 22.10, 67.20),
        # gusset blend onto the bar top, top edge, left chamfer
        ("A", 21.08, 64.97, 19.31, 63.24), ("A", 18.01, 62.37, 16.48, z1),
        ("L", -31.47, z1), ("L", p.bar_x0, 58.59), ("L", p.bar_x0, z0),
    ]
    return [(p.bar_x0, p.bar_z0)] + moves


def _spine(p: Params) -> cq.Workplane:
    start_moves = _spine_profile(p)
    return _prism_xz(start_moves[0], start_moves[1:], p.bar_y[0], p.bar_y[1])


def _web_front(p: Params) -> cq.Workplane:
    """Column fill for y > 0, capped by the s_wall underside: y-z polygon
    left of the sweep's top boundary, extruded across the web."""
    prof = [
        ("L", -12.0, 107.0), ("L", 11.55, 106.6),
        ("A", 11.65, 105.03, 10.77, 101.48),
        ("L", 1.43, 78.01), ("A", 0.49, 74.99, 0.04, 71.85),
        ("L", -0.02, 62.05), ("L", -12.0, 62.05),
    ]
    wp = cq.Workplane("YZ", origin=(p.web_x[0], 0, 0)).moveTo(-12.0, 62.05)
    return _path(wp, prof[:-1]).extrude(p.web_x[1] - p.web_x[0])


def _s_wall(p: Params) -> cq.Workplane:
    wp = cq.Workplane("YZ", origin=(p.wall_x[0], 0, 0)).moveTo(*S_WALL_START)
    return _path(wp, S_WALL).extrude(p.wall_x[1] - p.wall_x[0])


def _soften(wp: cq.Workplane, selector, r: float) -> cq.Workplane:
    """Edge-break a component before union (the reference rounds/chamfers
    nearly every outer edge ~0.4-0.8). Best-effort: sharp beats broken,
    and a fillet that 'succeeds' into an invalid shell is discarded too."""
    sel = wp.edges(selector) if isinstance(selector, str) else selector(wp)
    for op in (lambda s: s.fillet(r), lambda s: s.chamfer(r * 0.75)):
        try:
            out = op(sel)
            if out.val().isValid():
                return out
        except Exception:
            pass
    return wp


def _profile_wire(start, moves, y: float) -> cq.Wire:
    wp = _path(cq.Workplane("XZ", origin=(0, y, 0)).moveTo(*start), moves)
    obj = wp.val()
    if not isinstance(obj, cq.Wire):
        obj = wp.wire().val()
    assert isinstance(obj, cq.Wire)
    return obj


def _ridge(p: Params, side: int) -> cq.Solid:
    # three sections: the tip profile holds to y~9.25, so the transition to
    # the wall profile rolls like the reference's rounded corner instead of
    # ruling straight across (which overbuilt the pocket's right shoulder)
    wall, mid = (RIDGE_WALL, RIDGE_MID) if side > 0 else (RIDGE_WALL_B, RIDGE_MID_B)
    return cq.Solid.makeLoft([
        _profile_wire(RIDGE_START, wall, side * p.plate_y_in),
        _profile_wire(RIDGE_START, mid, side * 9.40),
        _profile_wire(RIDGE_START, RIDGE_TIP, side * p.snug_hw),
    ], False)


def _wall_ramp(pts, y0: float, y1: float, rise: float, sink: float = 2.5) -> cq.Solid:
    """Smooth rise of the channel floor into a wall: a ruled wedge lofted
    between a floor-level ribbon at y0 and a raised ribbon at y1, following
    the floor path (2D left-normals point off the floor)."""
    ns = []
    for i in range(len(pts)):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, len(pts) - 1)]
        tx, tz = b[0] - a[0], b[1] - a[1]
        m = math.hypot(tx, tz)
        ns.append((tz / m, -tx / m))

    # taper the lift toward both path ends so the wedge fades out instead
    # of stopping on a square face (those read as sharp tabs in overage)
    w = [1.0] * len(pts)
    if len(pts) > 2:
        w[0] = w[-1] = 0.25
        w[1] = w[-2] = 0.7

    def ribbon(y, lift):
        top = [cq.Vector(px + nx * lift * wi, y, pz + nz * lift * wi)
               for (px, pz), (nx, nz), wi in zip(pts, ns, w)]
        bot = [cq.Vector(px - nx * sink, y, pz - nz * sink)
               for (px, pz), (nx, nz) in reversed(list(zip(pts, ns)))]
        ring = top + bot
        return cq.Wire.makePolygon(ring + [ring[0]])

    return cq.Solid.makeLoft([ribbon(y0, 0.0), ribbon(y1, rise)], True)


def _ziptie_cuts(p: Params) -> list[cq.Solid]:
    """Rotated-rect tunnels under the bed, with swept scoop mouths: the
    tunnel section curls smoothly up out of the floor (3-wire loft), the
    wide soft troughs the reference shows at each station."""

    def rect_wire(cx, cz, u, v, y, w, h, vshift):
        c = cq.Vector(cx, y, cz) + v * vshift
        pts = [c + u * su * (w / 2) + v * sv * (h / 2)
               for su, sv in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
        return cq.Wire.makePolygon(pts + [pts[0]])

    cuts = []
    for cx, cz, ang in ZIPTIES:
        a = math.radians(ang)
        u = cq.Vector(math.cos(a), 0, math.sin(a))
        v = cq.Vector(-math.sin(a), 0, math.cos(a))  # -v points at the floor
        plane = cq.Plane(origin=(cx, 3.1, cz), xDir=u, normal=(0, -1, 0))
        cuts.append(cq.Workplane(plane).rect(p.zt_long, p.zt_short)
                    .extrude(6.2).val())
        for s in (1, -1):
            # trough shape from the floor maps: stays deep to y~5.3, then
            # climbs steeply and emerges by y~7
            cuts.append(cq.Solid.makeLoft([
                rect_wire(cx, cz, u, v, s * 3.0, p.zt_long, 2.0, 0.0),
                rect_wire(cx, cz, u, v, s * 5.3, p.zt_long, 3.0, -0.4),
                rect_wire(cx, cz, u, v, s * 6.1, p.zt_long, 2.0, -2.0),
                rect_wire(cx, cz, u, v, s * 7.2, p.zt_long, 2.0, -2.9),
            ], True))
    return cuts


def _holes(_p: Params) -> list[cq.Solid]:
    """Every censused hole/bore as its full segment STACK — bores as
    cylinders, tapers (chamfers/countersinks) as cones. Generated, working."""
    cuts = []
    for axis, u, v, r, t0, t1, _status, segs in HOLES:
        a = _AXES[axis]
        (ux, uy, uz), (vx, vy, vz) = _UV[axis]
        base = cq.Vector(ux * u + vx * v, uy * u + vy * v, uz * u + vz * v)
        if not segs:
            segs = (("bore", r, r, t0, t1),)
        for kind, r0, r1, s0, s1 in segs:
            pad_lo = 0.3 if abs(s0 - t0) < 0.05 else 0.11
            pad_hi = 0.3 if abs(s1 - t1) < 0.05 else 0.11
            start = base + a * (s0 - pad_lo)
            length = (s1 - s0) + pad_lo + pad_hi
            if kind == "bore" or abs(r1 - r0) < 0.02:
                cuts.append(cq.Solid.makeCylinder(max(r0, r1), length, start, a))
            else:
                cuts.append(cq.Solid.makeCone(r0, r1, length, start, a))
    return cuts


# ---------------------------------------------------------------------------
# Assembly
# ---------------------------------------------------------------------------


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()

    # spine back-face border, above the arch mouths (their tiny lead arcs
    # can't host a fillet)
    solid = _soften(
        _spine(p),
        lambda wp: wp.edges("<Y").edges(
            cq.selectors.BoxSelector((-40, -13, 58.5), (40, -11, 110))),
        0.45)
    solid = solid.union(_web_front(p))
    # s_wall end caps chamfered: the flat extrusion ends otherwise poke
    # through the reference's swept (x-varying) surface as sharp tabs
    solid = solid.union(
        _soften(_soften(_s_wall(p), "<X", 0.9), ">X", 0.6))

    # arm: one smooth full-width floor; base ramps ease it into the walls,
    # and a second, higher ramp pair forms the knuckle-zone entry funnel
    solid = solid.union(
        _soften(_prism_xz(BED_START, BED, -12.0, 12.0), "<Y or >Y", 0.45))
    # wall-base fillets, BACK side only: there they bury into the rim and
    # read as blends. The front versions floated in the open channel like
    # bolted-on tongues (George's catch) — living without ~0.7 of fillet
    # fidelity beats fake-looking geometry in the visible cable path.
    solid = solid.union(_wall_ramp(FLOOR_PATH, -6.9, -8.2, 1.3))
    solid = solid.union(_wall_ramp(FLOOR_PATH[7:], -8.1, -10.45, 2.2))

    # small ledge where the bar's right end steps out under the wall foot —
    # only meaningful while the bar actually reaches it (skipped for the
    # 8mm remix bar, where the foot/bar junction is George's to re-blend)
    if p.bar_y[1] > -1.0:
        solid = solid.union(_soften(
            cq.Workplane("XZ", origin=(0, -0.75, 0)).moveTo(25.90, 59.20)
            .lineTo(28.15, 59.60).lineTo(28.15, 62.10).lineTo(25.90, 62.10)
            .close().extrude(3.9), "|Y", 0.8))
    else:
        # short-bar remix: the s_wall foot would hang in air — pinch its
        # underside back onto the bar's front face with a ~45deg wedge
        # (x-limited to stay inside the bar's rounded right end)
        yb = p.bar_y[1]
        solid = solid.union(
            cq.Workplane("YZ", origin=(22.10, 0, 0)).moveTo(yb - 0.3, 57.00)
            .lineTo(-0.05, 61.30).lineTo(yb - 0.3, 61.30).close()
            .extrude(3.10))
        # the freed band is where the V-wheels spin: scallop their swept
        # discs out of anything encroaching (the wedge corner, foot corner)
        for bx in p.barrel_x:
            solid = solid.cut(cq.Solid.makeCylinder(
                p.wheel_r, p.wheel_y[1] - p.wheel_y[0],
                cq.Vector(bx, p.wheel_y[0], p.barrel_z), cq.Vector(0, 1, 0)))

    solid = solid.union(_soften(
        _soften(_prism_xz(BACK_RIM_START, BACK_RIM, -8.0, -12.0), "<Y", 0.8),
        ">Y", 0.4))
    solid = solid.union(_prism_xz(WEDGE_START, WEDGE, 8.0, 12.0))
    for side, plate in ((+1, (PLATE_START, PLATE)),
                        (-1, (BACK_PLATE_START, BACK_PLATE))):
        y_out = side * (p.plate_y_in + p.plate_t)
        solid = solid.union(_soften(_soften(
            _prism_xz(plate[0], plate[1], side * p.plate_y_in, y_out),
            "|Y", 0.7), ">Y" if side > 0 else "<Y", 0.6))
        solid = solid.union(_ridge(p, side))

    # the swept wall's free end tapers: the foot's bottom edge rises toward
    # the free end, the head crowns in at the top right
    solid = solid.cut(_prism_xz((29.50, 58.00), [
        ("L", 29.50, 61.20), ("L", 34.90, 67.00), ("L", 34.90, 58.00),
    ], -12.0, 12.0))
    solid = solid.cut(_prism_xz((34.86, 106.00), [
        ("L", 32.50, 116.90), ("L", 36.00, 116.90), ("L", 36.00, 106.00),
    ], -12.0, 12.0))

    for cut in _holes(p) + _ziptie_cuts(p):
        solid = solid.cut(cut)
    return solid


def show():
    from cadlib import preview, reference

    ref = reference.load_reference(REFERENCES[0], center="xy")
    try:
        preview.show(build(), ref, alphas=[1.0, 0.3])
    except NotImplementedError:
        preview.show(ref)


if __name__ == "__main__":
    show()
