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

Measured against the donor: +3.9% volume, 3.6 cm3 added and 1.1 cm3 missing
on 65 cm3. Every remaining site is accounted for — the inner fin sits 1.57
outboard because the slot is wider (intended), and the top of the outer wall
is square where the donor tapers.

Omitted deliberately: the donor's taper in the top 20 mm, where the outer
wall's y-extent shrinks from 11 to 0. Ours holds y=11 to the top.

Preview:  cad show ikea_lack.cornerpart_rear
Verify:   cad diff ikea_lack.cornerpart_rear
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, donor_refs
from .sections import csink_screws, in_donor_frame

REFERENCES = donor_refs("cornerpart_rear")


@dataclass
class Params:
    # envelope, in the donor's own centred frame
    x0: float = -39.0
    x1: float = 39.0
    y0: float = -21.0
    y1: float = 21.0
    height: float = 78.0

    base_h: float = 3.0        # donor: base plate
    step_z: float = 9.0        # donor deck: where the full-depth slab steps in
    step_x: float = 14.0       # donor
    # The back flange keeps running to full width above that step — the slab
    # narrows at z=9 but the 3 mm wall behind it carries on to x=39 until 17.
    back_wall_z: float = 19.0  # donor
    slab_top: float = 52.95    # donor deck — the panel sits on this
    slab_y1: float = 4.0       # donor: slab is 25 deep, y -21..4
    wall: float = 3.0          # donor
    back_wall_y1: float = -18.0    # donor: flange survives the bores
    tower_x1: float = -19.0    # donor: how far the tower's flange runs
    tower_y1: float = 11.0     # donor: outer wall height in the tower

    # base-plate chamfer on the +X+Y side (donor outline)
    chamfer_pts: tuple[tuple[float, float], ...] = (
        (-16.0, 21.0), (4.0, 21.0), (14.0, 11.0), (26.5, 11.0), (39.0, -1.5),
    )

    # O15 lightening bores through Y, at (x, z)
    bore_d: float = 15.0
    bores: tuple[tuple[float, float], ...] = (
        (-25.39, 13.61), (-25.39, 42.39), (3.39, 13.61), (3.39, 42.39),
        (-11.0, 28.0),
    )

    # screws, as measured
    base_screw: tuple[float, float] = (-12.5, 11.0)     # through the plate, in Z
    wall_screw: tuple[float, float] = (11.0, 26.5)      # through outer wall, in X
    back_screw: tuple[float, float] = (31.5, 14.5)      # through back wall, in Y
    tower_screw: tuple[float, float] = (-24.5, 70.5)    # through tower flange, in Y
    corner_r: float = 1.0


def _slab(p: Params, x1: float, z0: float, z1: float) -> cq.Workplane:
    """One band of the pedestal: full-depth slab plus the tall outer wall."""
    body = (
        cq.Workplane("XY")
        .box(x1 - p.x0, p.slab_y1 - p.y0, z1 - z0, centered=False)
        .translate((p.x0, p.y0, z0))
    )
    wall = (
        cq.Workplane("XY")
        .box(p.wall, p.y1 - p.y0, z1 - z0, centered=False)
        .translate((p.x0, p.y0, z0))
    )
    return body.union(wall)


def post(p: Params | None = None) -> cq.Workplane:
    """The pedestal in the donor's own centred frame, corner at x0/y0."""
    p = p or Params()
    s = SPEC
    slot = s.panel_slot

    # -- base plate, with the +X+Y corner chamfered off -------------------
    base = (
        cq.Workplane("XY")
        .polyline([*p.chamfer_pts, (p.x1, p.y0), (p.x0, p.y0), (p.x0, p.y1)])
        .close()
        .extrude(p.base_h)
    )

    # -- slab, in two steps ----------------------------------------------
    body = base
    body = body.union(_slab(p, p.x1, p.base_h, p.step_z))
    body = body.union(_slab(p, p.step_x, p.step_z, p.slab_top))
    body = body.union(
        cq.Workplane("XY")
        .box(p.x1 - p.x0, p.back_wall_y1 - p.y0, p.back_wall_z - p.step_z,
             centered=False)
        .translate((p.x0, p.y0, p.step_z))
    )

    # -- tower: outer wall, slot, inner fin, on a back flange ------------
    # Only when there is height left for one. `cornerpart_w_hinge` is the
    # same pedestal stopped at 53 with no tower at all, so it sets
    # slab_top == height and takes this branch out.
    tz = p.height - p.slab_top
    if tz <= 0:
        return _drill(p, body, s)

    flange = (
        cq.Workplane("XY")
        .box(p.tower_x1 - p.x0, p.back_wall_y1 - p.y0, tz, centered=False)
        .translate((p.x0, p.y0, p.slab_top))
    )
    outer = (
        cq.Workplane("XY")
        .box(p.wall, p.tower_y1 - p.y0, tz, centered=False)
        .translate((p.x0, p.y0, p.slab_top))
    )
    fin = (
        cq.Workplane("XY")
        .box(p.wall, p.slab_y1 - p.y0, tz, centered=False)
        .translate((p.x0 + p.wall + slot, p.y0, p.slab_top))
    )
    body = body.union(flange).union(outer).union(fin)

    # -- lightening bores through Y --------------------------------------
    # Start the cutter ON the slab's front face and extrude INTO the part.
    # An "XZ" workplane's normal is -Y, so a positive extrude runs -Y: from
    # y=slab_y1 down to y=back_wall_y1, leaving the flange. Built at the
    # origin instead it lands at y -40..-18 — outside the slab entirely,
    # removing the flange and leaving five O15 discs of slab uncut.
    cutters = [
        cq.Workplane("XZ", origin=(0, p.slab_y1, 0))
        .center(x, z)
        .circle(p.bore_d / 2)
        .extrude(p.slab_y1 - p.back_wall_y1)
        .val()
        for x, z in p.bores
    ]
    body = body.cut(cq.Compound.makeCompound(cutters))
    return _drill(p, body, s)


def _drill(p: Params, body: cq.Workplane, s) -> cq.Workplane:
    """The measured screw pattern. Each plane sits on the face you drive from,
    normal pointing out of the material, because cskHole cuts along -normal."""
    body = csink_screws(
        body.copyWorkplane(cq.Workplane("XY", origin=(0, 0, p.base_h))),
        [p.base_screw], s,
    )
    body = csink_screws(
        body.copyWorkplane(cq.Workplane("YZ", origin=(p.x0 + p.wall, 0, 0))),
        [p.wall_screw], s,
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
    return in_donor_frame(post(p), "cornerpart_rear", top=False)


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.cornerpart_rear")


if __name__ == "__main__":
    show()
