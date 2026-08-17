"""hinge — door hinge leaf, x4 (2 + 2 mirrored). Pivots on a cut-down M4.

The donor's assembly note: take an M4x30, cut the head off, leave 24 mm of
threaded rod, and push one into each hinge. The leaf's knuckle rides on
that rod inside `cornerpart_w_hinge`.

Donor: IL2_hinge_x2.stl, 35 x 25 x 9, Ø4.20 bore along the 25 axis at the
knuckle end. That 4.20 on a 4.0 rod is the one fit the donor got right —
`pin_clr` keeps it, deliberately.

Simplified from the donor: its bore is interrupted where the knuckle
interleaves with the mating part; ours runs the full width. The rounded
knuckle end is modelled — the manual is explicit that it faces outward.

Preview:  cad show ikea_lack.hinge
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, donor_refs


# Donor STL this family replaces. polyview and `cad views` draw it in
# translucent gold over the model, so a clean-room part can be checked
# against the original by eye.
REFERENCES = donor_refs("hinge")

@dataclass
class Params:
    length: float = 35.0     # donor
    width: float = 25.0      # donor: along the pin axis
    thick: float = 9.0       # donor
    # Donor bores at -12.5, which leaves 5.0 to the end on a 4.5 radius —
    # so its end isn't a clean semicircle. Derived here so the leaf closes
    # at exactly `length`, putting the bore 0.5 further out than the donor.
    knuckle_x: float | None = None


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = SPEC
    r = p.thick / 2
    knuckle_x = p.knuckle_x if p.knuckle_x is not None else -(p.length / 2 - r)

    # leaf, with the knuckle end rounded to the full thickness
    body = (
        cq.Workplane("XZ")
        .moveTo(knuckle_x, r)
        .lineTo(p.length / 2, r)
        .lineTo(p.length / 2, -r)
        .lineTo(knuckle_x, -r)
        .radiusArc((knuckle_x, r), r)
        .close()
        .extrude(p.width / 2, both=True)
        .translate((0, 0, r))
    )
    # the pin bore — along the leaf's width
    return (
        body.copyWorkplane(cq.Workplane("XZ", origin=(0, -p.width / 2, 0)))
        .pushPoints([(knuckle_x, r)])
        .circle(s.pin_bore / 2)
        .cutThruAll()
    )


def mirrored(p: Params | None = None) -> cq.Workplane:
    """The other hand, x2 of the x4.

    Flipped in Z, not in X. Every mirrored twin in this kit except
    top_panel_cornerpart is a Z flip — the donor's mirrored STLs have the
    same x and y bounds as their base and a negated z. Mirroring the wrong
    axis still yields a valid solid of the right envelope, so nothing but a
    comparison against the donor catches it.
    """
    return build(p).mirror("XY")


def show():
    from cadlib.preview import show_object

    show_object(build(), name="ikea_lack.hinge")


if __name__ == "__main__":
    show()
