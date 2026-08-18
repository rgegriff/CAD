"""cornerpart_rear — rear corner bracket, x4. Structural heart of the stage.

A pedestal, not a post. Mapped off the donor by sampling solidity on a grid
at a dozen heights (winding order in a traced outline is ambiguous; point
containment is not), the form is three bands:

    z  0.. 3   base plate, 78 x 42, +X+Y corner chamfered off
    z  3..53   slab 25 deep (y -21..4) with a tall outer wall carried up to
               y=+21, lightened by five O15 bores through Y. The slab steps
               in from x=39 to x=14 at z=9; the 3 mm flange behind it keeps
               running to full width until z=19.
    z 53..78   a 25 mm TOWER: outer wall, panel slot, inner fin, standing on
               a back flange that runs out to x=-19.

The slot only exists in the tower, and its floor is the z=52.95 deck. That
is where the acrylic panel's bottom edge sits — and 78-53 = 25 matches the
slot height in `acrylic_glass_holder`, which continues the same groove along
the runs between corners. The slab below is pedestal, not panel grip.

Donor cut that slot 3.00 for a 3 mm sheet like every other one; here it is
`SPEC.panel_slot`, so the inner fin moves outboard with the stock instead of
the sheet not fitting.

The donor breaks every exposed 90 deg corner, and they are load-bearing
detail rather than cosmetics: the base plate's 45 deg cut carries up through
the slab (without it the slab's outboard front corner overhangs nothing),
the back wall and tower flange are broken 4 x 4 at their free ends, and the
outer wall's front edge is a stepped ramp, not square. All of that is
modelled, taken off vertical sections.

The five O15 bores are driver clearance, not lightening. Four of them bottom
out on the back flange with a plain screw hole through into the leg; the
centre one carries no screw and stays open.

There are TWO panel slots, and they are the same slot twice: the vertical
one in the tower and a horizontal one between the base plate and the slab.
The diagonal mirror maps one onto the other, so both take `SPEC.panel_slot`
and both widen together with the stock. Treating them as separate features
is how the horizontal one ended up left at 3.00 while the vertical one grew.

Measured against the donor: -0.3% volume. The residue is 1.7 cm3 added and
1.8 cm3 missing on 65 cm3, and it is a symmetric PAIR — the same 1.57 band
at each slot, on both sides of the ledger — plus clearance holes that
actually clear (4.0 on a 3.5 screw, 4.4 on M4) where the donor cut nominal.
Both are the intended changes. Sampling the donor on a 2 mm grid, 0 of 31941
points break the mirror; ours breaks it at 138, all at feature edges.

Preview:  cad show ikea_lack.cornerpart_rear
Verify:   cad diff ikea_lack.cornerpart_rear
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, print_refs
from .sections import csink_screws, in_donor_frame, to_print_frame

# Print-frame reference, matching the part's own orientation.
REFERENCES = print_refs("cornerpart_rear")


@dataclass
class Params:
    """The part is mirror-symmetric about the XZ diagonal, and that is the
    key to it — George spotted it and it explains everything at once.

    The map is (x, y, z) -> (z + x0, y, x - x0), swapping the two panel
    directions and leaving y alone. It works because the part is 78 in x and
    78 in z. Under it, every feature has a partner and they were measured
    twice, independently, from two different sections:

        step_x   14   <->  slab_top    53
        tower_x1 -19  <->  back_wall_z 20
        slot_x0  15   <->  fin_z0      54
        base plate outline <-> outer wall front edge (the SAME curve)
        base chamfer to (39, -1.5) <-> top cut through (y=-1.5, z=78)

    So only the x-space half is a parameter here; the z-space half is
    derived. That is not tidiness: hold them apart and widening one slot
    without the other silently breaks the symmetry, which is exactly the
    bug this replaced.
    """

    # envelope, in the donor's own centred frame
    x0: float = -39.0
    x1: float = 39.0
    y0: float = -21.0
    y1: float = 21.0

    wall: float = 3.0          # donor
    slab_y1: float = 4.0       # donor: slab is 25 deep, y -21..4
    back_wall_y1: float = -18.0    # donor: flange survives the bores
    tower_y1: float = 11.0     # donor: outer wall height in the tower

    # x-space primitives; their z-space partners come off the mirror
    step_x: float = 14.0       # donor
    tower_x1: float = -19.0    # donor: how far the tower's flange runs

    edge_ch: float = 4.0       # 45 deg breaks on outboard top corners
    step_fillet: float = 1.0   # donor r=1.00 where the slab steps in at x=14
    top_cut_y: float = -1.5    # where the 45 deg corner cut crosses y

    # The shared edge curve, in x-space as (x, y). Used directly as the base
    # plate's outline and, mirrored, as the outer wall's front edge.
    edge_profile: tuple[tuple[float, float], ...] = (
        (4.0, 21.0), (14.0, 11.0), (26.5, 11.0), (39.0, -1.5),
    )

    # The O15s are driver clearance, not lightening: each of the four corner
    # ones bottoms out on the flange with a plain screw hole through it into
    # the leg. A section at y=-19.5 shows four r=1.75 holes at exactly the
    # bore centres — plain, not countersunk, since the head bears on the bore
    # floor. The centre bore has no screw and stays open right through.
    through_bore: tuple[float, float] = (-11.0, 28.0)

    # cornerpart_w_hinge is this pedestal stopped short, where the diagonal
    # symmetry no longer holds (78 in x, 53 in z). Only it sets these.
    height_override: float | None = None
    # Where the outer wall's front ramp stops climbing and goes flat. On the
    # pedestal that is the top of the part; on cornerpart_w_hinge the wall
    # tops out at 51.55 while the slab beside it carries on to 53, so the
    # two are not the same number and clipping the wall to `height` made it
    # 1.4 mm too tall over the whole flat.
    wall_top: float | None = None

    # ---- derived from the mirror; do not set these by hand --------------
    @property
    def mir(self) -> float:
        """Offset taking an x-space coordinate to its z-space partner."""
        return -self.x0

    @property
    def height(self) -> float:
        if self.height_override is not None:
            return self.height_override
        return self.x1 - self.x0

    @property
    def slot(self) -> float:
        """Panel slot, the same in both directions because they are one
        feature seen twice."""
        return SPEC.panel_slot

    @property
    def base_h(self) -> float:
        return self.wall

    @property
    def slot_z1(self) -> float:
        return self.base_h + self.slot

    @property
    def step_z(self) -> float:
        return self.slot_z1 + self.wall

    @property
    def slab_top(self) -> float:
        return self.step_x + self.mir

    @property
    def back_wall_z(self) -> float:
        return self.tower_x1 + self.mir

    @property
    def slot_x0(self) -> float:
        """Inboard end of the horizontal slot — the same plane as the slab's
        outboard face, not 1 mm outboard of it.

        The donor offsets these by 1 mm (slot wall 15.00, slab face 14.00,
        and their mirror partners 54.00 and 53.00). Deliberately not copied:
        that offset leaves the fin standing 1 mm clear of the block it should
        bear on, which is a floating finger, and leaves this wall out of
        plane with the bored box for no reason anyone could name. Collapsing
        each pair to one number seats the fin and squares the wall, and costs
        1 mm against the donor in two symmetric places.
        """
        return self.step_x

    @property
    def fin_z0(self) -> float:
        """Mirror partner of slot_x0 — so the fin bears on the slab top."""
        return self.slab_top

    @property
    def chamfer_pts(self) -> tuple[tuple[float, float], ...]:
        return ((self.x0, self.y1), *self.edge_profile)

    @property
    def wall_profile(self) -> tuple[tuple[float, float], ...]:
        """The edge curve in z-space: (y, z) instead of (x, y)."""
        return tuple((y, x + self.mir) for x, y in self.edge_profile)

    # O15 lightening bores through Y, at (x, z)
    # (x, z, diameter). Per-bore, because cornerpart_w_hinge does not share
    # this set: it has three O15, one O10 at the centre, and a rectangular
    # hinge recess where the pedestal has its fifth bore.
    bores: tuple[tuple[float, float, float], ...] = (
        (-25.39, 13.61, 15.0), (-25.39, 42.39, 15.0),
        (3.39, 13.61, 15.0), (3.39, 42.39, 15.0),
        (-11.0, 28.0, 15.0),
    )

    # screws, as measured
    base_screw: tuple[float, float] = (-12.5, 11.0)     # through the plate, in Z
    wall_screw: tuple[float, float] = (11.0, 26.5)      # through outer wall, in X
    back_screw: tuple[float, float] = (31.5, 14.5)      # through back wall, in Y
    tower_screw: tuple[float, float] = (-24.5, 70.5)    # through tower flange, in Y
    corner_r: float = 1.0


def _chamfer_line(p: Params) -> tuple[tuple[float, float], tuple[float, float]]:
    """The base plate's 45 deg cut across the +X+Y corner, as two points."""
    return p.chamfer_pts[-2], p.chamfer_pts[-1]      # (26.5, 11) -> (39, -1.5)


def _flange(p: Params, x0: float, x1: float, z0: float, z1: float,
            outboard: int) -> cq.Workplane:
    """The 3 mm back flange between z0 and z1, with its top outboard corner
    broken 45 deg the way the donor breaks every exposed one.

    `outboard` is +1 when the free end is at x1, -1 when it's at x0. Built as
    a profile rather than a box-then-chamfer: selecting the edge afterwards
    is what produced an invalid solid on top_panel_cornerpart, because the
    selector also caught the groove edges.
    """
    c = p.edge_ch
    if outboard > 0:
        pts = [(x0, z0), (x1, z0), (x1, z1 - c), (x1 - c, z1), (x0, z1)]
    else:
        pts = [(x1, z0), (x0, z0), (x0, z1 - c), (x0 + c, z1), (x1, z1)]
    return (
        cq.Workplane("XZ", origin=(0, p.back_wall_y1, 0))
        .polyline(pts)
        .close()
        .extrude(p.back_wall_y1 - p.y0)
    )


def _slab(p: Params, x1: float, z0: float, z1: float,
          chamfer: bool = False) -> cq.Workplane:
    """One band of the pedestal: full-depth slab plus the tall outer wall.

    `chamfer` carries the base plate's 45 deg corner cut up through the band.
    The donor does this and it matters structurally: without it the slab's
    outboard front corner overhangs the chamfered plate below with nothing
    under it. Derived from `chamfer_pts` rather than restated, so the plate
    and the slab above it can't drift apart.
    """
    if chamfer:
        (cx, cy), (_ex, ey) = _chamfer_line(p)
        # where that 45 deg line crosses the slab's front face
        x_at_front = cx + (cy - p.slab_y1)
        body = (
            cq.Workplane("XY")
            .polyline([
                (p.x0, p.y0), (x1, p.y0), (x1, ey),
                (x_at_front, p.slab_y1), (p.x0, p.slab_y1),
            ])
            .close()
            .extrude(z1 - z0)
            .translate((0, 0, z0))
        )
    else:
        body = (
            cq.Workplane("XY")
            .box(x1 - p.x0, p.slab_y1 - p.y0, z1 - z0, centered=False)
            .translate((p.x0, p.y0, z0))
        )
    return body


def _outer_wall(p: Params) -> cq.Workplane:
    """The tall outer wall, full height, with the donor's stepped front edge.

    Built once over the whole height rather than per band, because its front
    edge ramps across band boundaries — squaring it off is what left the two
    largest ADDED sites on the part.
    """
    # Clipped to this part's height: cornerpart_w_hinge is the same wall
    # stopped at 53, and an unclipped profile would carry it to 78 and blow
    # the envelope.
    top = p.wall_top if p.wall_top is not None else p.height
    pts = [(p.y0, 0.0), (p.y1, 0.0)]
    prev = (p.y1, 0.0)
    for y, z in p.wall_profile:
        if z < top:
            pts.append((y, z))
            prev = (y, z)
            continue
        t = (top - prev[1]) / (z - prev[1])
        pts.append((prev[0] + t * (y - prev[0]), top))
        break
    else:
        pts.append((prev[0], top))
    pts.append((p.y0, top))

    return (
        cq.Workplane("YZ", origin=(p.x0, 0, 0))
        .polyline(pts)
        .close()
        .extrude(p.wall)
    )


def _top_cut(p: Params) -> cq.Workplane:
    """Everything above the tower's 45 deg top plane, as one cutter.

    One plane, not a chamfer per feature: it runs through (y=top_cut_y,
    z=height) at 45 deg toward +Y, so the fin and the outer wall each get
    the break their own y-extent implies. Cutting once is why they agree.
    """
    over = 10.0
    return (
        cq.Workplane("YZ", origin=(p.x0, 0, 0))
        .polyline([
            (p.top_cut_y, p.height),
            (p.y1 + over, p.height - (p.y1 + over - p.top_cut_y)),
            (p.y1 + over, p.height + over),
            (p.top_cut_y, p.height + over),
        ])
        .close()
        .extrude(p.x1 - p.x0)
    )


def post(p: Params | None = None) -> cq.Workplane:
    """The pedestal in the donor's own centred frame, corner at x0/y0."""
    p = p or Params()
    s = SPEC
    slot = p.slot

    # -- base plate, with the +X+Y corner chamfered off -------------------
    base = (
        cq.Workplane("XY")
        .polyline([*p.chamfer_pts, (p.x1, p.y0), (p.x0, p.y0), (p.x0, p.y1)])
        .close()
        .extrude(p.base_h)
    )

    # -- slab, in two steps ----------------------------------------------
    body = base
    # Below the second slot the slab stops short at slot_x0; above it, the
    # slab runs full width again. That gap IS the slot.
    body = body.union(_slab(p, p.slot_x0, p.base_h, p.slot_z1))
    body = body.union(_slab(p, p.x1, p.slot_z1, p.step_z, chamfer=True))
    body = body.union(_slab(p, p.step_x, p.step_z, p.slab_top))
    # The flange runs the full width from the base plate up, not just from
    # the step — it is what closes the back of that slot.
    body = body.union(_flange(p, p.x0, p.x1, p.base_h, p.back_wall_z, +1))
    body = body.union(_outer_wall(p))
    # The wall's cap applies to its whole column, not just the wall solid:
    # the slab occupies the same x band and would otherwise carry on to the
    # part's full height there. The donor tops the entire x0..x0+wall strip
    # at wall_top.
    if p.wall_top is not None and p.wall_top < p.height:
        body = body.cut(
            cq.Workplane("XY")
            .box(p.wall, p.y1 - p.y0, p.height - p.wall_top + 1, centered=False)
            .translate((p.x0, p.y0, p.wall_top))
        )

    # -- driver-clearance bores through Y --------------------------------
    # Cut BEFORE the tower branch. They used to sit after it, so the early
    # return for a towerless post skipped them entirely and
    # cornerpart_w_hinge came out with no large bores at all — a silent
    # miss that validity, envelope and volume checks all sailed past.
    #
    # Start the cutter ON the slab's front face and extrude INTO the part.
    # An "XZ" workplane's normal is -Y, so a positive extrude runs -Y: from
    # y=slab_y1 down to y=back_wall_y1, leaving the flange. Built at the
    # origin instead it lands at y -40..-18 — outside the slab entirely,
    # removing the flange and leaving the discs of slab uncut.
    # The centre one carries on through the flange; the rest stop at it.
    cutters = [
        cq.Workplane("XZ", origin=(0, p.slab_y1, 0))
        .center(x, z)
        .circle(d / 2)
        .extrude(
            p.slab_y1 - (p.y0 if (x, z) == p.through_bore else p.back_wall_y1)
        )
        .val()
        for x, z, d in p.bores
    ]
    body = body.cut(cq.Compound.makeCompound(cutters))

    # -- tower: outer wall, slot, inner fin, on a back flange ------------
    # Only when there is height left for one. `cornerpart_w_hinge` is the
    # same pedestal stopped at 53 with no tower at all, so it sets
    # slab_top == height and takes this branch out.
    tz = p.height - p.slab_top
    if tz <= 0:
        return _drill(p, body, s)

    # tower flange, broken at its own free end (x=-19, z=78)
    flange = _flange(p, p.x0, p.tower_x1, p.slab_top, p.height, +1)
    # The fin starts at the slot floor, above the slab top.
    fin = (
        cq.Workplane("XY")
        .box(p.wall, p.slab_y1 - p.y0, p.height - p.fin_z0, centered=False)
        .translate((p.x0 + p.wall + slot, p.y0, p.fin_z0))
    )
    body = body.union(flange).union(fin)
    # Tower only. cornerpart_w_hinge does NOT share this: its top carries a
    # different profile entirely — a 45 deg front chamfer, a flat, and a
    # notch for the hinge leaf to sweep through. Applying this to it made
    # the volume look better (+2.3% to +0.3%) while the shape got worse,
    # which is the whole argument against trusting volume.
    body = body.cut(_top_cut(p))

    return _drill(p, body, s)


def _drill(p: Params, body: cq.Workplane, s) -> cq.Workplane:
    """The measured screw pattern.

    Each plane sits on the face you DRIVE FROM, normal out of the material,
    because cskHole cuts along -normal. Which face that is comes off the
    donor's hole stacks, not from what seems natural:

      base   taper 3.55->1.85 over z 0.00->1.70, then the bore  -> head at
             the UNDERSIDE, so the plane is "YX" (normal -Z) at z=0
      wall   taper 3.55->1.85 over x -39.00->-37.30              -> head on
             the OUTER face, so "ZY" (normal -X) at x=-39
      flange bore first, then taper 1.85->3.85 to y=-18.10       -> head on
             the inner face, "ZX" (normal +Y) at y=-18

    Getting base and wall backwards puts both countersinks on the far side of
    their plate — the hole still drills, and nothing in an envelope or
    validity check notices.
    """
    body = csink_screws(
        body.copyWorkplane(cq.Workplane("YX", origin=(0, 0, 0))),
        [(p.base_screw[1], p.base_screw[0])], s,
    )
    body = csink_screws(
        body.copyWorkplane(cq.Workplane("ZY", origin=(p.x0, 0, 0))),
        [(p.wall_screw[1], p.wall_screw[0])], s,
    )
    # plain screw holes at the bottom of each driver-clearance bore
    seats = [(x, z) for x, z, _d in p.bores if (x, z) != p.through_bore]
    if seats:
        body = (
            body.copyWorkplane(cq.Workplane("ZX", origin=(0, p.back_wall_y1, 0)))
            .pushPoints([(z, x) for x, z in seats])
            .circle(s.screw_hole / 2)
            .cutBlind(-(p.back_wall_y1 - p.y0))
        )
    pts = [p.back_screw]
    if p.height > p.slab_top:
        pts.append(p.tower_screw)
    for pt in pts:
        body = csink_screws(
            body.copyWorkplane(
                cq.Workplane("ZX", origin=(0, p.back_wall_y1, 0))
            ),
            [(pt[1], pt[0])], s,
        )
    return body


def build(p: Params | None = None) -> cq.Workplane:
    return to_print_frame(
        in_donor_frame(post(p), "cornerpart_rear", top=False)
    )


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.cornerpart_rear")


if __name__ == "__main__":
    show()
