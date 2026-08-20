"""Rolling-ring CVT axis — cage, knuckles, and swashplate collar (prototype v1).

A closed-loop "threadless leadscrew" test rig: a smooth 12 mm rod spins in
frame-mounted pillow blocks; three 623ZZ bearings, tilted off-axis, grip it and
turn rotation into linear travel (lead = pi*d*tan(theta)). The twist under
test: the tilt angle is *actuated* — a rotating collar (a linear swashplate)
ties all three bearing yokes together so one servo sets lead, direction, and
ratio on the fly, while a linear encoder closes the position loop and absorbs
traction creep.

Bodies (print plate = build(), assembled view = show()):
  hub_upper / hub_lower  clamshell cage split at the steering plane so the
                         one-piece knuckles drop in (bearing-cap style)
  knuckle (x3)           bearing yoke: clevis head, trunnion, crank lever
  collar                 swashplate ring; 3 axial slots engage the crank pins
  retainer               ring that captures the collar on its journal
  slider                 radially sprung block carrying the top knuckle
  foot                   bolt-on bracket down to an MGN12H rail carriage

Frame convention: rod axis = +Z, steering plane z = 0. Azimuths (math
convention, degrees): sprung slider knuckle 90, fixed knuckles 210/330,
foot 270, servo tab 150, split bolts + retainer screws 30/150/270.

Steering kinematics: each knuckle steers about the radial line through its
bearing's contact point (zero-scrub). The crank pin sits lever_e above the
steering plane, so collar rotation psi maps to tilt theta via
sin(theta) = psi_arc / lever_e. Carriage velocity = omega * r_rod * tan(theta).

Hardware (per cage): 3x 623ZZ; 3x M3x14 SHCS + nylock + washers (axles);
3x M3x8 grub (crank pins, threadlocked); 1x M3x12 grub + ~6 OD compression
spring (preload); 3x M3x16 SHCS (split bolts); 3x M3x10 SHCS (retainer);
2x M3x16 SHCS (foot, driven from inside the tube); 4x M3x8 (foot -> MGN12H).

Preview:  cad viewer start   then   cad show rolling_ring_cvt
          cad polyview rolling_ring_cvt --components   (per-body toggles,
          assembled placement from components())
          cad polyview rolling_ring_cvt --animate      (spinning rod, live
          theta slider — kinematics from animation_frame())
Export:   cad build rolling_ring_cvt
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cadquery as cq
import numpy as np

KNUCKLE_AZS = (90, 210, 330)  # slider knuckle at 90 (sprung), 210/330 fixed
FIXED_AZS = (210, 330)
SLIDER_AZ = 90
FOOT_AZ = 270
TAB_AZ = 150
BOLT_AZS = (30, 150, 270)


@dataclass
class Params:
    """All mm. Derived radii are properties so the stack stays consistent."""

    # Vitamins
    rod_d: float = 12.0
    brg_od: float = 10.0        # 623ZZ
    brg_w: float = 4.0
    brg_bore: float = 3.0

    # Knuckle
    head_d: float = 12.0        # clevis head cylinder around the bearing
    head_r0: float = 7.0        # head starts just off the rod surface
    cheek_flat: float = 5.5     # |rod-axis| of clevis cheek outer flats
    slot_clr: float = 0.3       # bearing slot clearance per side
    axle_d: float = 3.2         # M3 axle clearance
    trun_d: float = 8.0
    trun_clr: float = 0.4       # trunnion bore = trun_d + trun_clr
    trun_ext: float = 3.6       # trunnion past the hub OD gap (collar journal)
    seat_depth: float = 0.9     # spotface floor past the wall inner surface
    spot_d: float = 13.5        # spotface diameter around each trunnion bore
    lever_gap: float = 0.4      # hub OD -> lever inner face
    lever_t: float = 2.7        # lever plate thickness (radial); kept thin so
    #                             the tip's swept corners stay inside col_rin
    lever_e: float = 6.0        # crank arm: pin offset above steering plane
    lever_tip_d: float = 6.0
    pin_d: float = 3.0          # M3 grub crank pin
    pin_r1: float = 33.0        # pin tip radius (inside collar wall)
    max_theta: float = 50.0     # steering range, degrees

    # Hub
    wall_gap: float = 0.5       # bearing outer edge -> tube inner wall
    wall_t: float = 9.0
    hub_hz: float = 10.0        # tube half-height
    plate_z1: float = 13.0      # top plate spans hub_hz..plate_z1
    plate_rin: float = 6.5      # rod clearance through the top plate
    skirt_z1: float = 20.0      # collar journal skirt spans plate_z1..skirt_z1
    skirt_rin: float = 26.0
    bolt_r: float = 21.0        # split-bolt circle
    pilot_d: float = 2.5        # M3 thread-forming pilot
    clear_d: float = 3.2        # M3 clearance
    cbore_d: float = 6.2        # M3 SHCS head
    ret_screw_r: float = 27.75  # retainer screws, into skirt wall

    # Collar (swashplate)
    col_clr: float = 0.3        # lever face -> collar bore
    col_wall: float = 3.5
    col_z0: float = -2.0
    col_z1: float = 19.5
    slot_w: float = 3.4         # pin slot width (pin_d + 0.4)
    slot_z0: float = 1.5
    slot_z1: float = 9.5
    tab_r1: float = 40.0        # servo tab outer radius
    tab_w: float = 8.0
    tab_hole_r: float = 38.0    # pushrod hole (dia 2)

    # Retainer ring
    ret_rin: float = 24.5
    ret_rout: float = 31.0
    ret_z1: float = 22.5

    # Slider (sprung knuckle carrier)
    channel_w: float = 14.1
    channel_z0: float = -10.3   # open-bottom channel (floor block closes it)
    channel_z1: float = 8.05
    slider_w: float = 13.6
    slider_z0: float = -9.6
    slider_z1: float = 7.8
    boss_w: float = 16.1        # spring boss tangential width
    boss_r1: float = 31.5       # spring boss outer radius
    boss_z0: float = -10.0
    boss_z1: float = -4.5       # stays below the lever/trunnion swing (z >= -4)
    floor_z0: float = -12.0     # channel floor block under the tube rim
    grub_z: float = -6.4        # preload grub height
    spring_d: float = 6.0       # spring pocket in slider outer face
    spring_depth: float = 4.0

    # Foot (separate bracket) + MGN12H mount
    pad_w: float = 20.0         # flat pad on hub_lower OD
    pad_r1: float = 26.0
    foot_col_w: float = 16.0
    mount_r0: float = 35.0      # base plate top face (radial)
    mount_r1: float = 40.0      # base plate bottom = carriage top
    plate_hw: float = 22.5      # base plate half-width
    mgn_dx: float = 20.0        # MGN12H mounting holes: 20 x 25, M3
    mgn_dz: float = 25.0
    foot_screw_x: float = 5.0   # foot->hub screws at (+-x, z)
    foot_screw_z: float = -5.0

    # --- Derived ---
    @property
    def r_rod(self) -> float:
        return self.rod_d / 2

    @property
    def r_brg(self) -> float:
        return self.r_rod + self.brg_od / 2

    @property
    def r_wall_in(self) -> float:
        return self.r_rod + self.brg_od + self.wall_gap  # 16.5

    @property
    def r_wall_out(self) -> float:
        return self.r_wall_in + self.wall_t  # 25.5

    @property
    def r_lever0(self) -> float:
        return self.r_wall_out + self.lever_gap  # 25.9

    @property
    def r_trun_end(self) -> float:
        return self.r_lever0 + self.trun_ext  # 29.5

    @property
    def seat_r(self) -> float:
        """Flat shoulder-seat plane: the clevis head's flat end face must sit on
        a flat floor (spotface), not on the curved wall bore — a flat-ended
        cylinder's corners would bite ~1 mm into a curved surface."""
        return self.r_wall_in + self.seat_depth  # 17.4

    @property
    def col_rin(self) -> float:
        return self.r_trun_end + self.col_clr  # 29.8

    @property
    def col_rout(self) -> float:
        return self.col_rin + self.col_wall  # 33.3

    @property
    def skirt_rout(self) -> float:
        return self.col_rin - 0.3  # 29.5 journal for the collar bore

    @property
    def plate_rout(self) -> float:
        return self.skirt_rout

    @property
    def slot_hw(self) -> float:
        return self.brg_w / 2 + self.slot_clr  # bearing slot half-width

    def lead(self, theta_deg: float) -> float:
        """Travel per rod revolution at tilt theta."""
        return math.pi * self.rod_d * math.tan(math.radians(theta_deg))


# ---------------------------------------------------------------- helpers

def _ring(r_out: float, r_in: float, z0: float, z1: float) -> cq.Workplane:
    return (
        cq.Workplane("XY").workplane(offset=z0)
        .circle(r_out).circle(r_in).extrude(z1 - z0)
    )


def _vcyl(d: float, x: float, y: float, z0: float, z1: float) -> cq.Workplane:
    return (
        cq.Workplane("XY").workplane(offset=z0)
        .center(x, y).circle(d / 2).extrude(z1 - z0)
    )


def _radial_cyl(d, r0, r1, az, z_off=0.0, x_off=0.0) -> cq.Workplane:
    """Cylinder along the radial direction at azimuth az, spanning r0->r1."""
    return (
        cq.Workplane("XY").workplane(offset=r0).circle(d / 2).extrude(r1 - r0)
        .rotate((0, 0, 0), (1, 0, 0), -90)      # +Z -> +Y (radial at az 90)
        .translate((x_off, 0, z_off))
        .rotate((0, 0, 0), (0, 0, 1), az - 90)
    )


def _radial_box(w_tan, r0, r1, z0, z1, az) -> cq.Workplane:
    """Box: tangential width w_tan, radial span r0->r1, height z0->z1, at az."""
    return (
        cq.Workplane("XY")
        .box(w_tan, r1 - r0, z1 - z0)
        .translate((0, (r0 + r1) / 2, (z0 + z1) / 2))
        .rotate((0, 0, 0), (0, 0, 1), az - 90)
    )


def _az_xy(r: float, az: float) -> tuple[float, float]:
    a = math.radians(az)
    return r * math.cos(a), r * math.sin(a)


def place_radial(obj: cq.Workplane, az: float, theta: float = 0.0) -> cq.Workplane:
    """Map a knuckle-local part (steering axis +Z, rod axis -Y) to azimuth az.

    theta = steering tilt about the knuckle's own axis.
    """
    return (
        obj.rotate((0, 0, 0), (0, 0, 1), theta)
        .rotate((0, 0, 0), (1, 0, 0), -90)
        .rotate((0, 0, 0), (0, 0, 1), az - 90)
    )


def overlap_volume(a: cq.Workplane, b: cq.Workplane) -> float:
    """Boolean-intersection volume, 0.0 for disjoint bodies."""
    try:
        r = a.intersect(b)
        return sum(s.Volume() for s in r.vals() if s is not None)
    except Exception:
        return 0.0


# ---------------------------------------------------------------- bodies

def build_knuckle(p: Params | None = None) -> cq.Workplane:
    """One-piece bearing yoke, in knuckle-local frame.

    Local frame: steering axis = +Z (radial after placement), rod axis = -Y.
    The clevis head (dia head_d) holds the 623ZZ in a slot; the trunnion rides
    the hub bore; the lever plate carries the crank pin at (0, -lever_e).
    """
    p = p or Params()

    head = (
        cq.Workplane("XY").workplane(offset=p.head_r0)
        .circle(p.head_d / 2).extrude(p.seat_r - p.head_r0)
    )
    trunnion = (
        cq.Workplane("XY").workplane(offset=p.seat_r)
        .circle(p.trun_d / 2).extrude(p.r_trun_end - p.seat_r)
    )
    # Crank lever: just the arm — a trapezoid off the trunnion flanks plus the
    # pin-tip disc. The trunnion itself is the "hub" (they're integral), which
    # keeps the swept envelope small: worst case the (+-4, 0) roots swing to
    # 4*cos(40 deg) ~ 3.1 mm above the steering plane, clear of the spring
    # boss at z = boss_z1 for the full +-max_theta range.
    hw = p.trun_d / 2
    lever_2d = [
        cq.Workplane("XY").workplane(offset=p.r_lever0)
        .center(0, -p.lever_e).circle(p.lever_tip_d / 2).extrude(p.lever_t),
        cq.Workplane("XY").workplane(offset=p.r_lever0)
        .polyline([(-hw, 0), (hw, 0), (2.9, -p.lever_e), (-2.9, -p.lever_e)])
        .close().extrude(p.lever_t),
    ]

    k = head.union(trunnion)
    for piece in lever_2d:
        k = k.union(piece)

    # Clevis cheek flats (screw head / nut seats) at |y| = cheek_flat.
    for s in (1, -1):
        k = k.cut(
            cq.Workplane("XY")
            .box(20, 6.5, 12.5)
            .translate((0, s * (p.cheek_flat + 6.5 / 2), 11.25))
        )
    # Bearing slot straight through the head (leaves two cheeks); stops just
    # shy of the seat plane so the shoulder keeps a full bearing ring.
    k = k.cut(
        cq.Workplane("XY")
        .box(20, 2 * p.slot_hw, p.seat_r - 0.1 - 5.0)
        .translate((0, 0, (5.0 + p.seat_r - 0.1) / 2))
    )
    # Axle: M3 through both cheeks, along the (local) rod axis at the bearing.
    axle = (
        cq.Workplane("XY").workplane(offset=-12).circle(p.axle_d / 2).extrude(24)
        .rotate((0, 0, 0), (1, 0, 0), -90)
        .translate((0, 0, p.r_brg))
    )
    k = k.cut(axle)
    # Crank pin tap: M3 grub, radial, through the lever tip.
    k = k.cut(
        cq.Workplane("XY").workplane(offset=p.r_lever0 - 1)
        .center(0, -p.lever_e).circle(p.pilot_d / 2).extrude(p.lever_t + 2)
    )
    return k


def _hub_solid(p: Params) -> cq.Workplane:
    """Full hub before the clamshell split."""
    hub = _ring(p.r_wall_out, p.r_wall_in, -p.hub_hz, p.hub_hz)
    hub = hub.union(_ring(p.plate_rout, p.plate_rin, p.hub_hz, p.plate_z1))
    hub = hub.union(_ring(p.skirt_rout, p.skirt_rin, p.plate_z1, p.skirt_z1))
    # Spring boss outboard of the slider channel, plus the floor block that
    # closes the channel's open bottom and ties the boss back to the tube rim.
    hub = hub.union(
        _radial_box(p.boss_w, p.r_wall_out - 0.6, p.boss_r1,
                    p.boss_z0, p.boss_z1, SLIDER_AZ)
    )
    hub = hub.union(
        _radial_box(p.boss_w, p.r_wall_in, p.boss_r1,
                    p.floor_z0, -p.hub_hz + 0.01, SLIDER_AZ)
    )
    # Foot pad: flat mating face on the tube OD.
    hub = hub.union(
        _radial_box(p.pad_w, p.r_wall_out - 1.5, p.pad_r1, -p.hub_hz, 0, FOOT_AZ)
    )

    # Fixed trunnion bores, each with a flat-floored spotface so the clevis
    # head's flat shoulder seats square instead of digging its corners into
    # the curved wall bore.
    for az in FIXED_AZS:
        hub = hub.cut(
            _radial_cyl(p.trun_d + p.trun_clr, p.r_wall_in - 0.5,
                        p.r_wall_out + 0.5, az)
        )
        # Start below r_wall_in*cos(asin(spot_d/2 / r_wall_in)) ~ 15.06 — the
        # curved wall dips under the pocket footprint, so a shallower start
        # leaves corner slivers standing.
        hub = hub.cut(_radial_cyl(p.spot_d, p.r_wall_in - 1.5, p.seat_r, az))
    # Slider channel (through the wall; also opens the boss inner face so the
    # spring can live between grub tip and slider).
    hub = hub.cut(
        _radial_box(p.channel_w, p.r_wall_in - 1.5, p.pad_r1 + 1.0,
                    p.channel_z0, p.channel_z1, SLIDER_AZ)
    )
    # Preload grub tap through the boss wall.
    hub = hub.cut(
        _radial_cyl(p.pilot_d, p.pad_r1 - 1.5, p.boss_r1 + 0.1,
                    SLIDER_AZ, z_off=p.grub_z)
    )
    # Split bolts: clearance + head cbore in the upper half, pilot in the lower.
    for az in BOLT_AZS:
        x, y = _az_xy(p.bolt_r, az)
        hub = hub.cut(_vcyl(p.clear_d, x, y, 0, p.plate_z1 + 0.1))
        hub = hub.cut(_vcyl(p.cbore_d, x, y, p.plate_z1 - 3.4, p.plate_z1 + 0.1))
        hub = hub.cut(_vcyl(p.pilot_d, x, y, -8.0, 0))
        # Retainer-screw pilots in the skirt wall.
        rx, ry = _az_xy(p.ret_screw_r, az)
        hub = hub.cut(_vcyl(p.pilot_d, rx, ry, p.plate_z1 + 1.0, p.skirt_z1 + 0.1))
    # Foot screws: M3 clearance through wall + pad, driven from inside the tube
    # (straight shot through the slider channel before the slider goes in).
    for sx in (1, -1):
        hub = hub.cut(
            _radial_cyl(p.clear_d, p.r_wall_in - 0.5, p.pad_r1 + 0.1,
                        FOOT_AZ, z_off=p.foot_screw_z, x_off=sx * p.foot_screw_x)
        )
    return hub


def build_hub_upper(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    half = cq.Workplane("XY").box(200, 200, 80).translate((0, 0, 40))
    return _hub_solid(p).intersect(half)


def build_hub_lower(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    half = cq.Workplane("XY").box(200, 200, 80).translate((0, 0, -40))
    return _hub_solid(p).intersect(half)


def build_collar(p: Params | None = None) -> cq.Workplane:
    """Swashplate ring: rides the skirt journal, slots drive the crank pins."""
    p = p or Params()
    c = _ring(p.col_rout, p.col_rin, p.col_z0, p.col_z1)
    c = c.union(
        _radial_box(p.tab_w, p.col_rout - 0.1, p.tab_r1, p.col_z0, 1.5, TAB_AZ)
    )
    for az in KNUCKLE_AZS:
        c = c.cut(
            _radial_box(p.slot_w, p.col_rin - 1.0, p.col_rout + 1.0,
                        p.slot_z0, p.slot_z1, az)
        )
    tx, ty = _az_xy(p.tab_hole_r, TAB_AZ)
    c = c.cut(_vcyl(2.0, tx, ty, p.col_z0 - 0.1, 1.6))
    return c


def build_retainer(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    r = _ring(p.ret_rout, p.ret_rin, p.skirt_z1, p.ret_z1)
    for az in BOLT_AZS:
        x, y = _az_xy(p.ret_screw_r, az)
        r = r.cut(_vcyl(p.clear_d, x, y, p.skirt_z1 - 0.1, p.ret_z1 + 0.1))
    return r


def build_slider(p: Params | None = None) -> cq.Workplane:
    """Sprung block carrying the top knuckle's trunnion (radial float)."""
    p = p or Params()
    s = _radial_box(p.slider_w, p.r_wall_in, p.r_wall_out,
                    p.slider_z0, p.slider_z1, SLIDER_AZ)
    s = s.cut(
        _radial_cyl(p.trun_d + p.trun_clr, p.r_wall_in - 0.5,
                    p.r_wall_out + 0.5, SLIDER_AZ)
    )
    # Same shoulder counterbore as the hub's fixed stations.
    s = s.cut(_radial_cyl(p.spot_d, p.r_wall_in - 0.5, p.seat_r, SLIDER_AZ))
    s = s.cut(
        _radial_cyl(p.spring_d, p.r_wall_out - p.spring_depth,
                    p.r_wall_out + 0.1, SLIDER_AZ, z_off=p.grub_z)
    )
    return s


def build_foot(p: Params | None = None) -> cq.Workplane:
    """Bracket from the hub pad down to an MGN12H carriage (rod axis 40 mm up)."""
    p = p or Params()
    f = _radial_box(p.foot_col_w, p.pad_r1, p.mount_r0 + 0.1, -p.hub_hz,
                    p.hub_hz, FOOT_AZ)
    f = f.union(
        _radial_box(2 * p.plate_hw, p.mount_r0, p.mount_r1,
                    -p.plate_hw, p.plate_hw, FOOT_AZ)
    )
    # Threads for the two hub screws (M3 into pilot).
    for sx in (1, -1):
        f = f.cut(
            _radial_cyl(p.pilot_d, p.pad_r1 - 0.1, p.pad_r1 + 8.0,
                        FOOT_AZ, z_off=p.foot_screw_z, x_off=sx * p.foot_screw_x)
        )
    # MGN12H mount: 4x M3 clearance + head cbores from the top face.
    for sx in (1, -1):
        for sz in (1, -1):
            f = f.cut(
                _radial_cyl(3.4, p.mount_r0 - 0.1, p.mount_r1 + 0.1, FOOT_AZ,
                            z_off=sz * p.mgn_dz / 2, x_off=sx * p.mgn_dx / 2)
            )
            f = f.cut(
                _radial_cyl(6.5, p.mount_r0 - 0.1, p.mount_r0 + 2.6, FOOT_AZ,
                            z_off=sz * p.mgn_dz / 2, x_off=sx * p.mgn_dx / 2)
            )
    return f


# ------------------------------------------------------------- vitamins

def _bearing_local(p: Params) -> cq.Workplane:
    """623ZZ in knuckle-local frame (solid disc, on the rod at r_brg)."""
    return (
        cq.Workplane("XY").workplane(offset=-p.brg_w / 2)
        .circle(p.brg_od / 2).extrude(p.brg_w)
        .rotate((0, 0, 0), (1, 0, 0), -90)
        .translate((0, 0, p.r_brg))
    )


def bearing_vitamin(p: Params, az: float, theta: float = 0.0) -> cq.Workplane:
    """623ZZ in place (solid disc — visual + clearance checks)."""
    return place_radial(_bearing_local(p), az, theta)


def rod_vitamin(p: Params) -> cq.Workplane:
    return _vcyl(p.rod_d, 0, 0, -50, 70)


def collar_psi(p: Params, theta: float) -> float:
    """Collar rotation (deg) that tracks knuckle tilt theta (deg).

    Positive theta swings the pins to (lever_e*sin(theta), r) in each
    knuckle's azimuth frame — clockwise seen from +Z — so the collar
    counter-rotates: psi and theta have opposite signs."""
    r_pin = (p.r_trun_end + p.pin_r1) / 2
    return -math.degrees(p.lever_e * math.sin(math.radians(theta)) / r_pin)


# ------------------------------------------------------------- top level

def components(p: Params | None = None, theta: float = 25.0) -> dict:
    """Each body in assembly position (plus vitamins), for previewing the
    mechanism — the decomposition dict `cad polyview rolling_ring_cvt
    --components` registers as toggleable structures. theta = demo tilt."""
    p = p or Params()
    psi = collar_psi(p, theta)
    knuckle = build_knuckle(p)

    named: dict = {
        "hub_upper": build_hub_upper(p),
        "hub_lower": build_hub_lower(p),
    }
    for az in KNUCKLE_AZS:
        named[f"knuckle_{az}"] = place_radial(knuckle, az, theta)
        named[f"623zz_{az}"] = bearing_vitamin(p, az, theta)
    named.update(
        collar=build_collar(p).rotate((0, 0, 0), (0, 0, 1), psi),
        retainer=build_retainer(p),
        slider=build_slider(p),
        foot=build_foot(p),
        rod_12mm=rod_vitamin(p),
    )
    return named


# ------------------------------------------------------------- animation
# Contract for `cad polyview <part> --animate`: animation() gives each body in
# its LOCAL frame (tessellated once, in the rebuild worker), and the window
# re-poses them every frame with the rigid 4x4s from animation_frame() — the
# steering motion never needs a re-solve.

ROD_RPS = 0.5   # demo rod speed while playing, rev/s


def _rz4(deg: float) -> np.ndarray:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([
        [c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]])


def _rx4(deg: float) -> np.ndarray:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([
        [1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1.0]])


def _tz4(dz: float) -> np.ndarray:
    t = np.eye(4)
    t[2, 3] = dz
    return t


def _place_mat(az: float, theta: float) -> np.ndarray:
    """The place_radial() transform as a matrix."""
    return _rz4(az - 90) @ _rx4(-90) @ _rz4(theta)


def animation(p: Params | None = None) -> dict:
    """Local-frame bodies for the animated preview, keyed like components().

    The knuckles/bearings stay in the knuckle-local frame (steering axis +Z)
    so their placement lives entirely in animation_frame(); the rod grows a
    marker pin near its top end so spin reads on a smooth cylinder."""
    p = p or Params()
    knuckle = build_knuckle(p)
    brg = _bearing_local(p)
    bodies: dict = {
        "hub_upper": build_hub_upper(p),
        "hub_lower": build_hub_lower(p),
    }
    for az in KNUCKLE_AZS:
        bodies[f"knuckle_{az}"] = knuckle
        bodies[f"623zz_{az}"] = brg
    bodies.update(
        collar=build_collar(p),
        retainer=build_retainer(p),
        slider=build_slider(p),
        foot=build_foot(p),
        rod_12mm=rod_vitamin(p).union(
            _radial_cyl(3.0, 0.0, p.r_rod + 5.0, 0, z_off=65.0)),
    )
    return bodies


def animation_controls(p: Params | None = None) -> dict:
    """Slider specs: name -> (lo, hi, default)."""
    p = p or Params()
    return {"theta": (-p.max_theta, p.max_theta, 25.0)}


def animation_frame(dt: float, state: dict, p: Params | None = None, *,
                    theta: float = 25.0) -> dict[str, np.ndarray]:
    """Advance the mechanism by dt seconds; return name -> world 4x4 for
    every animation() body.

    Pass the same state dict every call — it carries the integrated rod
    phase and slide (dt=0 re-poses at the current tilt without advancing).
    The cage stays put and the rod both spins and slides through it: the
    same relative motion as the real mechanism's fixed rod and traveling
    cage, but it keeps the subject centered in the window."""
    p = p or Params()
    state["phi"] = (state.get("phi", 0.0) + 360.0 * ROD_RPS * dt) % 360.0
    # +z for +theta under CCW spin — the sign the bearings' no-slip
    # constraint demands (test_travel_direction_satisfies_no_slip)
    z = state.get("z", 0.0) + p.lead(theta) * ROD_RPS * dt
    state["z"] = (z + 20.0) % 40.0 - 20.0   # only the marker betrays the wrap

    eye = np.eye(4)
    tf = {n: eye for n in ("hub_upper", "hub_lower", "retainer", "slider", "foot")}
    for az in KNUCKLE_AZS:
        m = _place_mat(az, theta)
        tf[f"knuckle_{az}"] = m
        tf[f"623zz_{az}"] = m
    tf["collar"] = _rz4(collar_psi(p, theta))
    tf["rod_12mm"] = _tz4(state["z"]) @ _rz4(state["phi"])
    return tf


def build(p: Params | None = None) -> cq.Workplane:
    """Print plate: every printed body, laid flat, as one compound."""
    p = p or Params()
    knuckle = build_knuckle(p)
    plate = [
        # hub_upper: split face already at z=0 — print as modeled.
        build_hub_upper(p),
        # hub_lower: flip split-face-down.
        build_hub_lower(p).rotate((0, 0, 0), (1, 0, 0), 180).translate((72, 0, 0)),
        # foot: stand on the base-plate face.
        build_foot(p).rotate((0, 0, 0), (1, 0, 0), 90)
        .translate((-75, 0, p.mount_r1)),
        # collar: tab-end down (flat ring face on the bed, slots vertical).
        build_collar(p).translate((0, 95, -p.col_z0)),
        # retainer: flat ring.
        build_retainer(p).translate((75, 95, -p.skirt_z1)),
        # knuckles x3: lever-face down.
        *[
            knuckle.rotate((0, 0, 0), (1, 0, 0), 180)
            .translate((-60 + i * 26, 70, p.r_trun_end))
            for i in range(3)
        ],
        # slider: as modeled sits at az 90 — bring to bed level near origin.
        build_slider(p).translate((60, -60, -p.slider_z0)),
    ]
    return cq.Workplane("XY").newObject(
        [cq.Compound.makeCompound([w.val() for w in plate])]
    )


def show(theta: float = 25.0):
    """Assembled preview in the OCP viewer (theta = demo steering tilt)."""
    from cadlib import preview

    p = Params()
    comps = components(p, theta)
    print(
        f"theta={theta:.0f} deg -> lead={p.lead(theta):.1f} mm/rev, "
        f"collar psi={collar_psi(p, theta):.2f} deg"
    )
    preview.show(*comps.values(), names=list(comps))
