"""hinge — door hinge leaf, x4 (2 + 2 mirrored). Pivots on a cut-down M4.

Not a plate. Mapped off the donor it is a U-CHANNEL that grips the acrylic:
two 3 mm jaws at z 0..3 and 6..9 with a 3.00 gap between them, closed at the
back by a 2.9 wall and open toward +y, so the door's edge slides in. Same
construction as `acrylic_glass_cornerpart`, and the same consequence — that
gap is `SPEC.panel_slot`, so it tracks the stock.

A solid leaf was the whole of this part's former +41.2% volume.

At the other end, a knuckle: x -17.5..-6.5, narrower in y than the leaf
(18.8 against 25), rounded r=4.5 about x=-13.0, bored O4.18 through for the
cut-down M4 rod. Donor's assembly note: take an M4x30, cut the head off,
leave 24 mm of rod, push one into each hinge.

How it meets `cornerpart_w_hinge`, all measured off the two donor STLs:
the knuckle drops into that bracket's swept pocket (y 1.00..-18.00, 19.02
deep) and the leaf's shoulders straddle the pocket's two 2.98 walls —
2.98 + 19.02 + 2.98 = 24.98 against this leaf's 25.00. The rod presses
into the bracket (O4.00) and TURNS in this knuckle (O4.18), which is why
`SPEC.pin_bore` and `SPEC.pin_seat` are two different fits. The bracket's
bore is blind at +y with 0.98 of skin, so the 24 mm rod is inserted from
-y and bottoms out flush.

THE KNUCKLE MUST NOT GROW WITH THE STOCK. Its round is centred at x=-13.0
while the pin sits at -12.49, so it sweeps r = 4.5 + 0.51 = 5.01 about the
pin — inside the 5.50 no-go cylinder measured in `cornerpart_w_hinge`, with
0.49 to spare. Scale it with the panel slot and the swept radius goes to
5.80 and fouls the socket. So `knuckle_r` is a fixed donor number, not a
derived one, and that is deliberate.

The +X+Y corner is cut 45 deg, 6 x 6, on the line x + y = 24.

Preview:  cad show ikea_lack.hinge
Verify:   cad diff ikea_lack.hinge
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq

from .lack import SPEC, Spec, donor_refs

REFERENCES = donor_refs("hinge")


@dataclass
class Params:
    length: float = 35.0     # donor: x -17.5..17.5
    width: float = 25.0      # donor: y -12.5..12.5
    # NOT a free number — see thickness()/jaw(). Kept only as the floor
    # below which the channel is too thin to be worth printing.
    min_jaw: float = 1.60    # 4 perimeters at a 0.4 nozzle

    back_wall: float = 2.9   # donor: y -12.5..-9.6 closes the channel
    leaf_x0: float = -7.3    # donor: the leaf's own -X end
    root_x: float = -6.5     # donor: where the channel starts

    # knuckle — donor numbers, NOT derived. See the module docstring.
    knuckle_x: float = -13.0     # centre of the rounded end
    knuckle_r: float = 4.5       # donor
    # Length along the pin is NOT a donor number: it comes from the pocket
    # in cornerpart_w_hinge that receives it, via SPEC.knuckle_len. Donor
    # put an 18.78 knuckle in a 19.02 pocket — 0.12 a side on a joint that
    # has to turn. Centred, like the donor's (which sits at -0.09).
    pin_x: float = -12.49        # donor: offset 0.51 from the round's centre

    corner_cut: float = 6.0      # donor: 45 deg at +X+Y, on x + y = 24
    top_round: float = 2.0       # donor: fillet on the leaf's top -X edge


def thickness(p: Params | None = None) -> float:
    """Outer thickness — set by the KNUCKLE, not by the panel.

    The knuckle is a fixed 2 x knuckle_r because the bracket's pocket is a
    fixed 5.50 (see the module docstring), so letting the panel slot push
    the leaf thicker just makes the leaf stand proud of the knuckle. It
    floats off the bed by the difference at one end and stops short of the
    top by it at the other, which is an overhang to support and a step
    where the donor has one flush face.
    """
    p = p or Params()
    return 2 * p.knuckle_r


def jaw(p: Params | None = None, s: Spec | None = None) -> float:
    """One jaw of the channel — what's left after the slot takes its cut.

    This is the direction the stock change runs in now: a thicker sheet
    eats the jaws rather than growing the part. Donor's 3.00 jaw was for a
    3.00 slot with no clearance; the same 3 mm sheet here carries 0.60 of
    clearance and so lands at 2.70.
    """
    p = p or Params()
    s = s or SPEC
    return (thickness(p) - s.panel_slot) / 2


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    s = SPEC
    slot = s.panel_slot
    h = thickness(p)
    plate = jaw(p, s)
    if plate < p.min_jaw:
        raise ValueError(
            f"panel slot {slot:.2f} leaves a {plate:.2f} jaw in a {h:.2f} "
            f"leaf — below min_jaw {p.min_jaw:.2f}. Thicker stock than this "
            f"needs a bigger knuckle, and that needs the bracket's pocket "
            f"opened to match."
        )
    hx, hy = p.length / 2, p.width / 2
    mid = plate + slot / 2            # the panel's mid-plane, = h / 2

    # -- leaf: a block with the +X+Y corner cut off ------------------------
    # Starts at leaf_x0, NOT at -hx: the knuckle covers everything further
    # -X, and it is narrower in Y. Running the leaf the full length fills
    # the two corners beside the knuckle with material the donor doesn't
    # have.
    c = p.corner_cut
    leaf = (
        cq.Workplane("XY")
        .polyline([
            (p.leaf_x0, -hy), (hx, -hy), (hx, hy - c), (hx - c, hy),
            (p.leaf_x0, hy),
        ])
        .close()
        .extrude(h)
    )

    # -- round the leaf's top -X edge -------------------------------------
    # Filleted while the leaf is still a plain prism, so the edge selects
    # unambiguously. The knuckle is unioned on afterwards and fills the
    # round back in over its own y span, which is what the donor shows:
    # rounded out at the ends, square where the knuckle meets it.
    leaf = leaf.edges(
        cq.selectors.BoxSelector(
            (p.leaf_x0 - 0.5, -hy - 1, h - 0.5),
            (p.leaf_x0 + 0.5, hy + 1, h + 0.5),
        )
    ).fillet(min(p.top_round, plate - 0.4))

    # -- the channel: open toward +Y, closed by the back wall -------------
    leaf = leaf.cut(
        cq.Workplane("XY")
        .box(hx - p.root_x + 1, p.width, slot, centered=False)
        .translate((p.root_x, -hy + p.back_wall, plate))
    )

    # -- knuckle: rounded end, its own width, centred on the panel --------
    # "XZ" has normal -Y, so extrude runs toward -y: start at +knuckle_w/2.
    r = p.knuckle_r
    knuckle = (
        cq.Workplane("XZ", origin=(0, s.knuckle_len / 2, 0))
        .moveTo(p.knuckle_x, mid + r)
        .lineTo(p.root_x, mid + r)
        .lineTo(p.root_x, mid - r)
        .lineTo(p.knuckle_x, mid - r)
        .radiusArc((p.knuckle_x, mid + r), r)
        .close()
        .extrude(s.knuckle_len)
    )
    body = leaf.union(knuckle)

    # -- pin bore, right through the knuckle ------------------------------
    return (
        body.copyWorkplane(cq.Workplane("XZ", origin=(0, hy, 0)))
        .pushPoints([(p.pin_x, mid)])
        .circle(s.pin_bore / 2)
        .cutThruAll()
    )


def mirrored(p: Params | None = None) -> cq.Workplane:
    """The other hand, x2 of the x4. Mirrored across ZX, so Y is negated.

    The donor ships its twin flipped in Z instead, and BOTH are right: the
    part is 99.84% symmetric in Z, and Rx180 . mirror("XY") == mirror("ZX")
    exactly, so the two produce the same solid in different poses. Measured
    at 100.00% agreement after the rotation, not argued from the algebra.

    ZX is the one to keep, for a plain reason: negating Y leaves the part
    sitting at z 0..9 where it was, while negating Z puts it at -9..0 —
    under the bed, needing a re-datum before it can be sliced or compared.
    """
    return build(p).mirror("ZX")


def show():
    from cadlib.preview import show as _show

    _show(build(), names=["ikea_lack.hinge"])


if __name__ == "__main__":
    show()
