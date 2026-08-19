"""The facts layer for the IKEA Lack IL2 enclosure — measured, not guessed.

Nothing downstream hard-codes a fit. Every part module imports `SPEC` and
asks it for a slot width or a pocket depth, so re-cutting the whole system
for 4 mm acrylic is one number:

    SPEC.mat.panel_t = 4.0

Three groups live here, and the distinction matters:

  Table / Hardware  — the world. Facts about IKEA's table and the screws
                      and magnets in your parts bin. You don't get to
                      choose these; you measure them.
  Materials         — what you bought. Sheet stock and its nominal
                      thickness. Changing these is the point of the fork.
  Fits              — the clearances *we* choose, one per interface,
                      settled on the coupon. This is where the donor's
                      zero-clearance bugs get fixed.

Donor values are recorded alongside as DONOR_* so any part can be diffed
against the STL it replaces (`cad diff`), and so the fixes stay legible.

See docs/superpowers/specs/2026-08-16-ikea-lack-il2-design.md
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# THE WORLD (measured facts — change only when reality does)
# ---------------------------------------------------------------------------


@dataclass
class Table:
    """IKEA Lack side table.

    NOMINAL until you measure yours — IKEA's product page is a marketing
    document, and particleboard legs vary. Set `measured=True` once you've
    put calipers on the real thing; the coupon report will stop nagging.
    """

    leg: float = 50.0        # leg cross-section, square
    top_w: float = 550.0     # tabletop, square
    top_t: float = 50.0      # tabletop thickness (hollow honeycomb board)
    height: float = 450.0    # floor to tabletop top
    measured: bool = False


@dataclass
class Hardware:
    """What goes through the holes. Straight off the donor's BOM."""

    screw_d: float = 3.5     # 3.5 x 12 wood screw, ~200 of them
    screw_len: float = 12.0
    csink_d: float = 7.70    # measured countersink major dia on donor parts
    csink_depth: float = 2.0

    m4: float = 4.0          # M4x16 handle screws, M4x30 hinge screws
    nut_af: float = 8.0      # M4 hexnut / head recess, measured Ø8.00 in grip

    pin_d: float = 4.0       # hinge pin: an M4x30 with the head cut off,
    pin_len: float = 24.0    # leaving 24 mm of threaded rod

    # Measured stock, NOT the donor's BOM. Rettex31 specifies 8x 10 x 2 discs
    # and cuts pockets to suit; George's are 6 x 3. Bigger in the axis that
    # matters least and smaller in the one that does, so the pockets get
    # shallower in plan and DEEPER than the donor's jaw is thick — see
    # acrylic_glass_cornerpart, whose jaw now derives from this.
    magnet_d: float = 6.0    # donor BOM: 10.0
    magnet_t: float = 3.0    # donor BOM: 2.0


# ---------------------------------------------------------------------------
# WHAT YOU BOUGHT (the reason this is parametric)
# ---------------------------------------------------------------------------


def inch(x: float) -> float:
    """Imperial stock in a metric model: inch(5 / 32) -> 3.969."""
    return x * 25.4


@dataclass
class Materials:
    """Sheet stock. `panel_t` records the sheet — the *slot* gets the clearance.

    Sheet acrylic is badly labelled in both systems. "3 mm" cast commonly
    runs 3.2–3.4, and imperial is worse: stock sold as 1/4 in can measure
    5/32. Put the sheet's real thickness here, measured at several points
    (it varies across a sheet) and rounded to the thickest reading. Then
    `Fits.panel_clr` only has to cover that variance plus a sliding fit,
    instead of also absorbing the label's optimism.
    """

    panel_t: float = inch(5 / 32)   # 3.969 — 1/4 in stock, actual 5/32
    wood_t: float = 18.0                      # 15–22 acceptable per donor

    # Cut sizes. Acrylic's expansion coefficient is ~70e-6/K, so a 444 mm
    # panel grows past a millimetre if the enclosure runs 35 K over ambient
    # — cut these a couple of mm under the slot-to-slot span, or a hot
    # chamber will bow the panels. Thickness growth is negligible (~0.01),
    # so this is a sheet-size concern, not a slot-width one.
    side_sheet: tuple[float, float] = (444.0, 442.0)   # x3
    door_sheet: tuple[float, float] = (444.0, 220.0)   # x2
    wood_strip: tuple[float, float, float] = (550.0, 55.0, 18.0)  # x4


@dataclass
class Profile:
    """The acrylic-holder cross-section, measured off the donor.

    Shared by every family that grips a panel — the glass holder, the top
    holder, and both cornerparts all carry this same section. Only `height`
    is a donor *value* rather than a donor constraint: see `Spec.holder_h`,
    which derives it, because a thicker sheet grows the slot and squeezes
    the screw boss below it.
    """

    width: float = 8.0        # back face to slot mouth: back_wall + slot depth
    back_wall: float = 3.0    # solid behind the slot
    finger: float = 2.7       # each lip either side of the slot
    donor_height: float = 20.0    # what the donor cut, for a 3 mm sheet


# ---------------------------------------------------------------------------
# WHAT WE CHOOSE (the coupon settles every one of these)
# ---------------------------------------------------------------------------


@dataclass
class Fits:
    """One named clearance per interface. Bold entries in the spec = fixes.

    Defaults are starting values. Print `parts/ikea_lack/coupon.py`, pick
    the column that works, write it here, and the whole system inherits it.
    """

    # acrylic panel in its slot   (donor: 0.00 — a 3.00 slot for a 3 mm sheet)
    panel_clr: float = 0.60
    panel_flare: float = 0.60    # TOTAL extra width at the mouth, both walls
    panel_slot_d: float = 5.0    # how deep the sheet sits in the slot
    flare_angle: float = 15.0    # lead-in, degrees off the slot axis. The
    # donor's was ~4–6°, which is draft rather than lead-in, and it spent
    # 3–4 of the 5 mm slot on taper — leaving barely 1 mm where both walls
    # run parallel. 15° over ~1.1 mm keeps ~3.9 mm of parallel engagement.

    csink_angle: float = 82.0    # wood-screw countersink included angle

    # magnet in its pocket        (donor: pocket depth 2.00–2.20 for a 2.0 magnet)
    magnet_clr: float = 0.40     # diametral
    magnet_sink: float = 0.15    # pocket deeper than the magnet — never proud

    # fasteners                   (donor: Ø3.50 for a 3.5 screw, Ø4.00 for M4)
    screw_clr: float = 0.50      # clearance hole: the screw must NOT bite here
    m4_clr: float = 0.40
    pin_clr: float = 0.20        # hinge pivot — donor's 0.20 was already right
    # The rod is NOT a clearance fit at both ends. It is pressed into the
    # bracket and the hinge turns on it, so the bracket's seat is nominal.
    # Give both ends clearance and the pivot has nothing holding it: the rod
    # walks out of the -y face, which is open. Donor: bracket O4.01, hinge
    # O4.18, measured off the two STLs. Kept as two named fits, not one.
    pin_press: float = 0.0
    # Knuckle in the bracket's pocket, along the pin. Donor left 19.02 of
    # pocket for an 18.78 knuckle — 0.12 a side, which is the same
    # zero-clearance habit as the acrylic slot, on a joint that has to turn.
    knuckle_clr: float = 0.40

    # printing
    leg_clr: float = 0.40        # bracket wrapping a 50 mm leg, per side
    first_layer_squish: float = 0.0   # nudge if your first layer runs wide
    boss_margin: float = 1.65    # material around a countersink, donor-measured


# ---------------------------------------------------------------------------
# THE SPEC OBJECT — what parts actually import
# ---------------------------------------------------------------------------


@dataclass
class Spec:
    table: Table = field(default_factory=Table)
    hw: Hardware = field(default_factory=Hardware)
    mat: Materials = field(default_factory=Materials)
    fit: Fits = field(default_factory=Fits)
    prof: Profile = field(default_factory=Profile)

    # -- acrylic ----------------------------------------------------------
    @property
    def panel_slot(self) -> float:
        """Slot width at its base. Donor: 3.00."""
        return self.mat.panel_t + self.fit.panel_clr

    @property
    def panel_mouth(self) -> float:
        """Slot width at the opening — the lead-in. Donor: 3.60."""
        return self.panel_slot + self.fit.panel_flare

    # -- the holder section -----------------------------------------------
    @property
    def csink_boss_h(self) -> float:
        """Height of material a countersunk wood screw needs to sit in.

        The countersink is the widest thing in the section, so it — not the
        3.5 mm shank — sets how much material has to live below the slot.
        """
        return self.hw.csink_d + 2 * self.fit.boss_margin

    @property
    def holder_h(self) -> float:
        """Holder profile height: two fingers, the slot mouth, a screw boss.

        Derived rather than fixed, because a thicker sheet widens the slot
        and eats the boss from above. The donor cut 20.0 for a 3 mm sheet,
        which left a 1.65 mm rim around the countersink; hold that rim and
        the height follows the stock instead of silently thinning out.
        """
        return 2 * self.prof.finger + self.panel_mouth + self.csink_boss_h

    @property
    def holder_rim_if_donor_height(self) -> float:
        """Rim left around the countersink if you keep the donor's 20.0.

        Negative means the countersink breaks out of the part. Below about
        0.8 you're down to two perimeters at a 0.4 nozzle — thin, on a strip
        that gets screwed down fourteen times.
        """
        boss = self.prof.donor_height - 2 * self.prof.finger - self.panel_mouth
        return (boss - self.hw.csink_d) / 2

    # -- magnets ----------------------------------------------------------
    @property
    def magnet_pocket_d(self) -> float:
        """Donor: 10.50."""
        return self.hw.magnet_d + self.fit.magnet_clr

    @property
    def magnet_pocket_t(self) -> float:
        """Donor: 2.20 (doorstop) / 2.00 (glass cornerpart) — inconsistent.

        Same on both mates here, so a closed door leaves 2 * magnet_sink of
        air between magnets and nothing stands proud.
        """
        return self.hw.magnet_t + self.fit.magnet_sink

    # -- fasteners --------------------------------------------------------
    @property
    def screw_hole(self) -> float:
        """Clearance hole for the wood screw. Donor: 3.50 (= nominal)."""
        return self.hw.screw_d + self.fit.screw_clr

    @property
    def m4_hole(self) -> float:
        """Donor: 4.00 (= nominal)."""
        return self.hw.m4 + self.fit.m4_clr

    @property
    def pin_bore(self) -> float:
        """Hinge pivot bore — the TURNING end, in `hinge`. Donor: 4.20."""
        return self.hw.pin_d + self.fit.pin_clr

    @property
    def pin_seat(self) -> float:
        """Pivot seat — the PRESSED end, in `cornerpart_w_hinge`. Donor: 4.00."""
        return self.hw.pin_d + self.fit.pin_press

    @property
    def knuckle_len(self) -> float:
        """Knuckle length along the pin, from the pocket that receives it."""
        return HINGE_POCKET_D - self.fit.knuckle_clr

    # -- structure --------------------------------------------------------
    @property
    def leg_socket(self) -> float:
        """Inside dimension of a bracket wrapping a Lack leg."""
        return self.table.leg + 2 * self.fit.leg_clr


SPEC = Spec()


# ---------------------------------------------------------------------------
# THE DONOR (reference only — never a boolean input)
# ---------------------------------------------------------------------------

DONOR_DIR = os.path.expanduser(
    "~/Documents/3D Printing/Ikea Lack Enclosure/IKEA_Lack_Enclosure_3Tables_light"
)

# The fits as the donor cut them. Kept so parts can be diffed against the
# STL they replace, and so "what did we actually change" stays answerable.
# Depth of the knuckle pocket in cornerpart_w_hinge, along the pin. Lives
# here rather than in either part because it is the interface BETWEEN them:
# the bracket cuts the pocket to it and the hinge sizes its knuckle from it,
# so putting it in one of the two parts would let them drift apart.
HINGE_POCKET_D = 19.0        # donor: pocket spans y 1.00..-18.00

DONOR_FITS = {
    "panel_t_design": 3.00,  # the sheet the donor was drawn around
    "panel_slot": 3.00,      # for a 3 mm sheet — zero clearance
    "panel_mouth": 3.60,
    "panel_slot_d": 5.00,
    "panel_back_wall": 3.00,
    "magnet_d_design": 10.00,   # the magnet the donor was drawn around
    "magnet_t_design": 2.00,
    "magnet_pocket_d": 10.50,
    "magnet_pocket_t_doorstop": 2.20,
    "magnet_pocket_t_cornerpart": 2.00,   # zero clearance on a 2.0 magnet
    "clip_jaw": 3.00,           # donor jaw: fits a 2.25 pocket with 0.75 roof
    "screw_hole": 3.50,      # for a 3.5 screw — zero clearance
    "csink_d": 7.70,
    "m4_hole": 4.00,         # zero clearance
    "pin_bore": 4.20,        # hinge — the turning end
    "pin_seat": 4.00,        # cornerpart_w_hinge — the pressed end, nominal
    "hinge_pocket_d": 19.02,      # measured: pocket y -18.00..1.02
    "hinge_knuckle_len": 18.78,   # measured: knuckle y -9.48..9.30
    "hinge_knuckle_bore": 10.00,   # x 24.90 deep, in cornerpart_w_hinge
    "nut_recess": 8.00,            # in grip
    "holder_h": 20.00,             # holder profile height, for that 3 mm sheet
    "holder_screw_z": 14.50,       # screw centre, down from the profile top
    "leg_socket": 50.00,           # connector arm 53 - 3 wall — nominal leg,
                                   # so the leg wrap is zero-clearance too
    "connector_arm": 53.00,
}

# name -> (x, y, z) bounding box of the donor STL, mm. Sanity gate for a
# re-model: same envelope, or a deliberate reason why not.
DONOR_BBOX = {
    "acrylic_glass_cornerpart": (25.0, 25.0, 9.0),
    "acrylic_glass_cornerpart_mirrored": (25.0, 25.0, 9.0),
    "acrylic_glass_holder": (197.0, 8.0, 20.0),
    "connector_base_tabletop": (53.0, 20.0, 53.0),
    "cornerpart_rear": (78.0, 42.0, 78.0),
    "cornerpart_w_hinge": (78.0, 42.0, 53.0),
    "doorstop": (50.8, 15.0, 14.0),
    "grip": (120.0, 23.0, 20.0),
    "grip_cover": (20.0, 20.0, 4.0),
    "hinge": (35.0, 25.0, 9.0),
    "hinge_mirrored": (35.0, 25.0, 9.0),
    "led_mount": (205.0, 19.25, 31.5),
    "top_acrylic_panel_holder": (205.0, 8.0, 20.0),
    "top_panel_cornerpart": (70.0, 70.0, 70.0),
    "top_panel_holder": (55.0, 6.0, 55.0),
}

# family -> donor STL filename (mirrors omitted; we generate those)
DONOR_STL = {
    "acrylic_glass_cornerpart": "IL2_acrylic_glass_cornerpart_x2.stl",
    "acrylic_glass_cornerpart_mirrored": (
        "IL2_acrylic_glass_cornerpart_mirrored_x2.stl"
    ),
    "acrylic_glass_holder": "IL2_acrylic_glass_holder_x14.stl",
    "connector_base_tabletop": "IL2_connector_base_tabletop_x4.stl",
    "cornerpart_rear": "IL2_cornerpart_rear_x4.stl",
    "cornerpart_w_hinge": "IL2_cornerpart_w_hinge_x2.stl",
    "doorstop": "IL2_doorstop_x2.stl",
    "grip": "IL2_grip_x2.stl",
    "grip_cover": "IL2_grip_cover_x4.stl",
    "hinge": "IL2_hinge_x2.stl",
    "hinge_mirrored": "IL2_hinge_mirrored_x2.stl",
    "led_mount": "IL2_led_mount_x6.stl",
    "top_acrylic_panel_holder": "IL2_top_acrylic_panel_holder_x2.stl",
    "top_panel_cornerpart": "IL2_top_panel_corneerpart_rear_x2.stl",  # sic
    "top_panel_holder": "IL2_top_panel_holder_x4.stl",
}


def donor(family: str) -> str:
    """Absolute path to the donor STL a family replaces, for `cad diff`."""
    try:
        return os.path.join(DONOR_DIR, DONOR_STL[family])
    except KeyError:
        raise KeyError(
            f"no donor STL for {family!r}; known: {sorted(DONOR_STL)}"
        ) from None


# family -> the donor STL's own (z_min, z_max).
#
# `cad diff` XY-centres the donor mesh and leaves Z alone, comparing against
# our part as built. So a part is only scoreable if it is XY-centred AND
# shares the donor's Z datum. Get that wrong and diff reports 100% added and
# 100% missing — two solids that never overlap — which says nothing about
# whether the shape is right. Half of these hang DOWN from z=0 and half
# stand UP from it; there is no convention to guess, only to record.
DONOR_Z = {
    "acrylic_glass_cornerpart": (0.00, 9.00),
    "acrylic_glass_cornerpart_mirrored": (-9.00, 0.00),
    "acrylic_glass_holder": (-20.00, 0.00),
    "connector_base_tabletop": (0.00, 53.00),
    "cornerpart_rear": (0.00, 78.00),
    "cornerpart_w_hinge": (0.00, 53.00),
    "doorstop": (-14.00, 0.00),
    "grip": (0.00, 20.00),
    "grip_cover": (0.00, 4.00),
    "hinge": (0.00, 9.00),
    "hinge_mirrored": (-9.00, 0.00),   # donor ships the twin below z=0
    "led_mount": (-27.00, 4.50),
    "top_acrylic_panel_holder": (-20.00, 0.00),
    "top_panel_cornerpart": (-5.00, 65.00),
    "top_panel_holder": (-55.00, 0.00),
}


# Families laid down for printing, and the rotation that does it (degrees
# about X). A part standing the way it sits in the enclosure is not a part
# ready to slice; see sections.to_print_frame for why +90 is the answer here.
PRINT_FRAME = {
    "cornerpart_rear": 90.0,
    "cornerpart_w_hinge": 90.0,
}

# Print-frame references live under build/, which is gitignored, because they
# are derived from Rettex31's STLs and this repo does not redistribute them.
# Regenerate with `python -m parts.ikea_lack.tools.make_print_refs`.
PRINT_REF_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "build", "print_refs",
)


# Extra spin about Z applied to a family's mirrored twin when laying it down.
#
# A mirror composed with a 180 degree Z rotation is another mirror:
# Rz180 . mirror(XZ) == mirror(ZY). So the donor's twin and our ZY hand are
# the SAME physical part in different orientations, and the reference only
# lines up once it is spun. Without this it reads as a different hand
# entirely — 60.5% agreement against 98.4% with it.
TWIN_SPIN_Z = {
    "cornerpart_w_hinge": 180.0,
}

# family -> rotation about X, in degrees, that puts the donor's twin into
# the pose we model it in. The donor flips the hinge in Z and we flip it in
# Y; Rx180 . mirror("XY") == mirror("ZX"), so the solids are equal and only
# the pose differs. Without this a correct mirror diffs as a total mismatch.
TWIN_SPIN_X = {
    "hinge": 180.0,
}


def donor_twin(family: str) -> str | None:
    """Path to the donor's mirrored twin STL, if it ships one."""
    try:
        name = DONOR_STL[family]
    except KeyError:
        return None
    for tail in ("_x2.stl", "_x1.stl", "_x4.stl"):
        if name.endswith(tail):
            cand = os.path.join(
                DONOR_DIR, name[: -len(tail)] + "_mirrored" + tail
            )
            return cand if os.path.isfile(cand) else None
    return None


def print_refs(family: str) -> list[str]:
    """REFERENCES for a print-framed family: the donor put through the same
    rotation, so `cad diff` still compares like with like.

    Empty when they have not been generated, so a preview still opens — the
    part is fine without a reference, only the comparison is lost.
    """
    path = os.path.join(PRINT_REF_DIR, f"{family}.stl")
    return [path] if os.path.isfile(path) else []


def donor_refs(family: str) -> list[str]:
    """REFERENCES entry for a family — the donor STL, if it's on this machine.

    Returns empty rather than a dead path when the donor folder isn't there,
    so a preview still opens on a machine that never downloaded it. polyview
    and `cad views` read REFERENCES and draw the STL in translucent gold over
    the model, which is how you eyeball a clean-room part against the
    original it replaces.
    """
    try:
        path = donor(family)
    except KeyError:
        return []
    return [path] if os.path.isfile(path) else []
