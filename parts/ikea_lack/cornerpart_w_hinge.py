"""cornerpart_w_hinge — front corner bracket carrying a hinge, x4 (2 + 2 mirrored).

The same pedestal as `cornerpart_rear`, stopped at 53 with no tower, plus
the hinge interface. Everything structural — base plate, slab, flange,
outer wall, corner breaks, screws — comes from `cornerpart_rear.post()`, so
the two cannot drift apart.

What it does NOT share is the bore set. The pedestal has five O15; this has
three, plus one O10 at the centre, plus a rectangular recess where the
pedestal's fifth bore would be. Measured, not assumed: scanning the donor
at y=2 the recess holds a constant 12 mm width from z=36 to z=46, and a
circle would taper over that span.

The hinge interface is two features, 13 mm apart, which is exactly the
distance from a `hinge` leaf's centre to its knuckle:

    leaf recess   12.70 x 12.50 at (-23.64, 40.54), blind y 3.80 -> -18.00
    pin bore      O4.00 at (-34.50, 48.00), through Y

That O4.00 on a 4 mm rod is nominal again, so the bore here is
`SPEC.pin_seat` — the PRESSED end of the pivot. The rod is a press fit
here and turns in the `hinge` leaf, so this bore is nominal while the
hinge's is +0.20. Donor cut them 4.00 and 4.18; that difference is the
joint working, not an inconsistency, so it survives as two named fits.

Preview:  cad show ikea_lack.cornerpart_w_hinge
Verify:   cad diff ikea_lack.cornerpart_w_hinge
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import cadquery as cq

from .cornerpart_rear import Params as PostParams
from .cornerpart_rear import post as build_post
from .lack import SPEC, print_refs
from .sections import in_donor_frame, to_print_frame

# Print-frame reference, matching the part's own orientation.
REFERENCES = print_refs("cornerpart_w_hinge")


@dataclass
class Params:
    height: float = 53.0     # donor: shorter than the rear post
    x0_wall: float = -39.0   # outer face, for the sweep box
    # The wall's top is NOT a flat. It is the top of a cylinder lying
    # along Y — it tracks the circumference of the hinge's swept volume.
    # Fitted to the donor at 0.02 mm: centre (-34.00, 48.00), r=5.00, max
    # residual 0.009 mm. Probing along y at fixed x reads it as a flat at
    # 51.55, which is what it looks like in exactly one section and is how
    # it got modelled as one.
    arc_at: tuple[float, float] = (-34.00, 48.00)
    arc_r: float = 5.00

    # The swept pocket's cylinder. Close to the wall's arc but NOT the same
    # one, and unlike the wall this is empirical rather than fitted: its
    # boundary is the union of a cylinder and a box, so a circle fit picks up
    # the straight part and lands at 0.79 mm residual against the wall arc's
    # 0.009. Scanned centre x {-34.5, -34.0} against r {5.0, 5.35, 5.7, 6.0};
    # the pin centre at 5.7 wins. Treat as measured-by-search, not derived.
    sweep_at: tuple[float, float] = (-34.50, 48.00)
    sweep_r: float = 5.50

    # This part's own bore set, (x, z, diameter). Three O15 and one O10;
    # the pedestal's fifth position is the hinge recess instead.
    bores: tuple[tuple[float, float, float], ...] = (
        (-25.39, 13.61, 15.0), (3.39, 13.61, 15.0), (3.39, 42.39, 15.0),
        (-11.0, 28.0, 10.0),
    )

    # hinge leaf recess — rectangular, not a bore
    recess_at: tuple[float, float] = (-23.60, 40.55)  # measured to 0.05
    recess_wh: tuple[float, float] = (12.50, 12.70)   # (x, z) — the census
    #                          prints these the other way round; x is 12.50.
    recess_r: float = 2.5        # arc centre (-27, 44), tangent both walls
    # Cutters must OVERSHOOT the faces they exit, or a sliver of skin
    # survives and the hole is not a hole. The recess exits the +y face
    # at 4.0 and the pin bore exits the -y face at -21; stopping exactly
    # on either leaves ~0.2 mm and ~1 mm of material respectively.
    recess_y1: float = 6.00      # overshoots the +y face at 4.0
    recess_y0: float = -18.00    # donor: it stops at the back flange
    recess_screw: tuple[float, float] = (-25.39, 42.39)  # donor, thru flange

    # Hinge pivot. The bore runs y +3..-20, NOT clean through: the swept
    # pocket eats its middle, so the donor's census reads it as two segments,
    # y -21..-18.1 and y 1..2.9.
    pin_at: tuple[float, float] = (-34.50, 48.00)      # donor
    pin_y1: float = 3.05     # donor: blind, ~1 mm of skin left at +y
    pin_y0: float = -23.0    # overshoots the -y face at -21

    # The leaf's swept volume: a cylinder about the pin unioned with a box
    # running out to the wall's outer face and up to the top. Radius read off
    # the arc in a y=-2 slice, whose right edge runs (-32, 43) to (-29, 46.5)
    # and fits a circle centred on the pin.
    sweep_x1: float = -29.5      # where the box edge stands
    sweep_y1: float = 1.0        # donor: the pocket spans y 1..-18
    sweep_y0: float = -18.0

    # DEPARTURE FROM THE DONOR, on purpose. The donor is solid below the
    # swept cylinder — probed at x=-38.5, z=38 it is material right across
    # y -18..1 — so its leaf stops opening once it reaches the wall. This
    # carries the pocket down the wall so the hinge can swing further.
    # None restores the donor's geometry exactly.
    # Outboard of the cylinder the pocket floor is FLAT at 43.0, because
    # the wall cuts the cylinder off before it climbs. Probing the floor
    # at 0.02 mm: from x=-36.4 inboard it tracks the cylinder to within
    # 0.02 at every point, and outboard of x=-36.8 it holds 43.0. The two
    # meet exactly at -36.8, which is the tangent — so this is one number,
    # not a second guessed surface.
    box_z0: float = 43.0


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = SPEC

    # Stopped at 53, which puts slab_top at the top and takes the tower
    # branch out of post(). Bores overridden — see the module docstring.
    post = replace(PostParams(), height_override=p.height, bores=p.bores)
    body = build_post(post)

    # -- the wall's cylindrical top ---------------------------------------
    # Cut everything in the wall's x band that stands above the hinge
    # cylinder. Built as (band minus cylinder) so the surface left behind IS
    # the cylinder, rather than a flat that happens to touch it.
    ax, az = p.arc_at
    # The band runs out to the cylinder's APEX, not just the wall's width.
    # The cylinder still governs the top at x -36..-34, where it climbs from
    # 52.55 to the part's own 53 — a 3 mm band leaves that stretch square.
    # It stops at the apex: past there the cylinder falls away again and
    # cutting to it would eat the flat top the donor keeps.
    band = (
        cq.Workplane("XY")
        .box(ax - post.x0, post.y1 - post.y0, post.height + 2 - az,
             centered=False)
        .translate((post.x0, post.y0, az))
    )
    cyl = (
        cq.Workplane("XZ", origin=(0, post.y1, 0))
        .center(ax, az)
        .circle(p.arc_r)
        .extrude(post.y1 - post.y0)
    )
    body = body.cut(band.cut(cyl))

    # -- hinge leaf recess -------------------------------------------------
    # Built as its own prism and subtracted, rather than cut from a
    # workplane: an "XZ" plane's normal is -Y, so extruding from recess_y1
    # runs toward the flange, which is the direction wanted, and building
    # the cutter explicitly makes that legible instead of depending on which
    # way cutBlind happens to go.
    # ONE corner is rounded, not four. Walking the donor at 0.5 mm, the
    # recess's left edge steps -29.5, -29, -28.5, -28, -27 as z rises to
    # 46.5, while the right edge holds -17.5 dead straight over the whole
    # span and the bottom cuts off abruptly. Filleting all four rounds three
    # corners the donor leaves square, which is material added in the one
    # place the diff still flagged.
    w, h = p.recess_wh
    r = p.recess_r
    recess = (
        cq.Workplane("XZ", origin=(0, p.recess_y1, 0))
        .center(*p.recess_at)
        .moveTo(-w / 2, -h / 2)
        .lineTo(w / 2, -h / 2)
        .lineTo(w / 2, h / 2)
        .lineTo(-w / 2 + r, h / 2)
        .radiusArc((-w / 2, h / 2 - r), -r)
        .close()
        .extrude(p.recess_y1 - p.recess_y0)
    )
    body = body.cut(recess)

    # -- swept hinge pocket -----------------------------------------------
    # The leaf rotates about the pin, so what has to be cleared is a cylinder
    # about the pin axis plus the box it sweeps into as it opens. Two simple
    # cutters unioned, spanning y 1..-18 — NOT the full depth, which is why
    # the pin bore survives on both sides of it.
    # The SAME cylinder the wall's top tracks — one feature seen on two
    # faces. A separate sweep_r left a residual at this boundary while the
    # wall matched exactly, which is the tell that they are not two things.
    sx, sz = p.sweep_at
    depth = p.sweep_y1 - p.sweep_y0
    sweep = (
        cq.Workplane("XZ", origin=(0, p.sweep_y1, 0))
        .center(sx, sz)
        .circle(p.sweep_r)
        .extrude(depth)
    )
    box = (
        cq.Workplane("XZ", origin=(0, p.sweep_y1, 0))
        .center((p.x0_wall + p.sweep_x1) / 2, (sz + p.height + 2) / 2)
        .rect(p.sweep_x1 - p.x0_wall, p.height + 2 - sz)
        .extrude(depth)
    )
    # Outboard of the tangent the floor is the flat, not the cylinder.
    tan_x = sx - math.sqrt(max(p.sweep_r ** 2 - (sz - p.box_z0) ** 2, 0.0))
    outer = (
        cq.Workplane("XZ", origin=(0, p.sweep_y1, 0))
        .center((p.x0_wall + tan_x) / 2, (p.box_z0 + p.height + 2) / 2)
        .rect(tan_x - p.x0_wall, p.height + 2 - p.box_z0)
        .extrude(depth)
    )
    body = body.cut(sweep.union(box).union(outer))

    # -- pin bore: y +3..-20, not clean through ---------------------------
    body = body.cut(
        cq.Workplane("XZ", origin=(0, p.pin_y1, 0))
        .center(*p.pin_at)
        .circle(s.pin_seat / 2)
        .extrude(p.pin_y1 - p.pin_y0)
    )

    # -- screw at the bottom of the recess, through the flange ------------
    rx, rz = p.recess_screw
    body = (
        body.copyWorkplane(
            cq.Workplane("ZX", origin=(0, post.back_wall_y1, 0))
        )
        .pushPoints([(rz, rx)])
        .circle(s.screw_hole / 2)
        .cutBlind(-(post.back_wall_y1 - post.y0))
    )
    return to_print_frame(
        in_donor_frame(body, "cornerpart_w_hinge", top=False)
    )


def mirrored(p: Params | None = None) -> cq.Workplane:
    """The donor's own twin, IL2_cornerpart_w_hinge_mirrored_x2.

    Flipped in Y, not Z. The donor's twin negates Z in the donor's frame, but
    build() now returns the part laid down for printing (+90 about X), and
    that rotation turns the donor's Z flip into a Y flip here. Checked against
    the donor twin put through the same transform: mirror("XZ") agrees 98.5%,
    mirror("XY") only 68.6%.

    Distinct from `cornerpart_w_hinge_mirrored`, which is the ZY mirror — the
    other hand across the enclosure, a different part.
    """
    return build(p).mirror("XZ")


def show():
    from cadlib.preview import show as _show

    _show(build(), names=["ikea_lack.cornerpart_w_hinge"])


if __name__ == "__main__":
    show()
