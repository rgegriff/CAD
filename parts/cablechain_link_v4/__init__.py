"""Ender 3 cable-chain link (v4.1) — parametric replica.

Rebuilt from the reference STL: George modeled the base, wheels, and knuckle
pin/socket against the overlay; the snap-hook and outer-arm side profiles were
ray-probed off the mesh. Verified with the 6-direction raycast to facet-noise
level (<0.6 mm everywhere the mesh is well-defined).

Source set: "Ender 3 Cable Chain" (Thing 2920060)
Reference:  references/cableChain_link_v4.1.stl   (24 x 28 x 12 mm)

Preview:
    1. Start the viewer:  cad viewer start
    2. `python -m parts.cablechain_link_v4`  (or `cad show cablechain_link_v4`)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cadquery as cq

REFERENCES = [
    "references/cableChain_link_v4.1.stl",
]


@dataclass
class Params:
    """Named dimensions (mm). Reference bbox: 24 (X) x 28 (Y) x 12 (Z)."""

    # Fill these in as you measure / overlay.
    base_depth: float = 12.308
    base_width: float = 10.36
    base_thickness: float = 1.640
    base_hole_depth: float = 8.448
    base_hole_width: float = 6.372
    #base_hole_depth: float = 3
    #base_hole_width: float = 3
    _base_hole_y_neg_dist: float = 2.451
    _base_hole_x_neg_dist: float = 2.950
    base_hole_y_pos: float = (base_depth/2 - base_hole_depth/2) - _base_hole_y_neg_dist
    base_hole_x_pos: float = (base_width/2 - base_hole_width/2) - _base_hole_x_neg_dist
    base_translate_y: float = -1.802
    base_translate_x: float = base_width/2
    
    wheel_thickness: float = 1.640
    wheel_outer_rad: float = 12/2
    
    inner_wheel_x_pos: float = 9.340
    inner_wheel_y_pos: float = -8.0
    outer_wheel_x_pos: float = 11.18
    outer_wheel_y_pos: float = 8

    knuckle_width: float = 1.840
    knuckle_outside_rad: float = 2/2
    knuckle_inside_rad: float = 4.12/2
    knuckle_scale_factor: float = 1.145250

    outside_strut_height: float = 5.5

def build(p: Params | None = None) -> cq.Workplane:
    """Build the cable-chain link.  <-- YOU implement this.

    The link is curvier than the lid (snap-fit knuckles), so expect more
    revolve/loft/fillet work and fewer flat boxes. Ping me for measurements.
    """
    p = p or Params()
    base = (cq
        .Workplane("XY")
        .box(p.base_width, p.base_depth, p.base_thickness)
            .edges(">Y and >Z")

        .chamfer(1.044) 
        .pushPoints([
            (
                p.base_hole_x_pos,
                p.base_hole_y_pos,
                0
            )
        ])
        .rect(p.base_hole_width, p.base_hole_depth)
        .cutThruAll()
        .translate(
            cq.Vector(
                p.base_translate_x,
                p.base_translate_y,
                0
            )
        )
    )


    inner_knuckle = (
        cq
        .Workplane("YZ")
        .circle(p.knuckle_inside_rad)
        .workplane(offset=p.knuckle_width)
        .circle(p.knuckle_outside_rad)
        .loft(ruled=True)
    )

    outer_knuckle = (
        cq
        .Workplane("YZ")
        .circle(p.knuckle_inside_rad*p.knuckle_scale_factor)
        .workplane(offset=p.knuckle_width)
        .circle(p.knuckle_outside_rad*p.knuckle_scale_factor)
        .loft(ruled=True)
    )


    wheel_1 = (
        cq.Workplane("YZ")
        .cylinder(p.wheel_thickness, p.wheel_outer_rad)
        .translate(
            cq.Vector(
                p.inner_wheel_x_pos,
                p.inner_wheel_y_pos,
                p.wheel_outer_rad
            )
        )
    )
    # --- Inner slab (x 8.52..10.16): block over the wheel + snap-hook tower.
    # Side profile measured off the reference: tower flat-topped at z=10.56,
    # full-height block behind it (y <= -5.15), tower rear face at y=-1.75.
    tower = (
        cq.Workplane("YZ")
        .polyline([
            (-8.0, 0.0),
            (-1.75, 0.0),
            (-1.75, 10.56),
            (-5.15, 10.56),
            (-5.15, 12.0),
            (-8.0, 12.0),
        ])
        .close()
        .extrude(p.wheel_thickness)
        .translate(cq.Vector(p.inner_wheel_x_pos - p.wheel_thickness / 2, 0, 0))
    )

    # Hook throat: the concave underside curve behind the tower (slab width).
    throat = (
        cq.Workplane("YZ")
        .polyline([
            (-1.75, 2.0),
            (-1.5, 2.30), (-1.25, 2.77), (-1.0, 3.32), (-0.75, 4.14),
            (-0.5, 5.86), (-0.3, 8.0), (-0.15, 10.56),
            (-1.75, 10.56),
        ])
        .close()
        .extrude(p.wheel_thickness)
        .translate(cq.Vector(p.inner_wheel_x_pos - p.wheel_thickness / 2, 0, 0))
    )

    # Hook wedge + catch: the underside is a plane dropping toward +x at
    # -2.6 mm/mm (the strengthening wedge into the body); spans past the slab
    # out to x=10.5. The flex slot is cut out of this after the unions.
    wedge = (
        cq.Workplane("XZ")
        .polyline([
            (8.52, 6.86),
            (10.5, 1.71),
            (10.5, 10.56),
            (8.52, 10.56),
        ])
        .close()
        .extrude(3.55)  # XZ extrudes toward -Y
        .translate(cq.Vector(0, 1.95, 0))  # -> spans y[-1.6, 1.95]
    )

    # Ramp continuation across the strip x[10.16,10.36] in front of the wedge.
    strip_ramp = (
        cq.Workplane("YZ")
        .polyline([
            (-3.9, 0.0),
            (-3.5, 1.45), (-3.0, 2.05), (-2.5, 2.77), (-2.0, 3.82),
            (-1.55, 4.8),  # overlaps the wedge front (y=-1.6) — no seam slit
            (-1.55, 0.0),
        ])
        .close()
        .extrude(0.2)
        .translate(cq.Vector(p.inner_wheel_x_pos + p.wheel_thickness / 2, 0, 0))
    )

    # Seat the knuckle's <X face onto wheel_1's >X face (what the assembly
    # "Plane" constraint was doing), then union everything into one solid.
    knuckle_seated = inner_knuckle.translate(
        wheel_1.faces(">X").val().Center() - inner_knuckle.faces("<X").val().Center()
    )
    inner_wheel = (
        wheel_1.union(tower).union(throat).union(wedge)
        .union(strip_ramp).union(knuckle_seated)
    )

    outer_wheel = (
        cq.Workplane("YZ")
        .cylinder(p.wheel_thickness, p.wheel_outer_rad)
        .translate(
            cq.Vector(
                p.outer_wheel_x_pos,
                p.outer_wheel_y_pos,
                p.wheel_outer_rad
            )
        )
    )
    # Socket for the mating link's knuckle — positioned here, but cut at the very
    # end so it punches through the wheel AND the arm together (no interference).
    socket = outer_knuckle.translate(
        cq.Vector(
            p.outer_wheel_x_pos - p.wheel_thickness / 2,
            p.outer_wheel_y_pos,
            p.wheel_outer_rad,
        )
    )


    # Outer-slab arm (YZ profile, measured off the reference): front ramp
    # tapering from the tip at y=-5.75 up to a flat top at 5.5, running
    # rearward under the disk to its bottom tangent.
    arm = (
        cq.Workplane("YZ")
        .polyline([
            (-5.75, 0.0),
            (-5.0, 0.38), (-4.5, 0.64), (-4.0, 1.04), (-3.5, 1.45),
            (-3.0, 2.05), (-2.5, 2.77), (-2.0, 3.82), (-1.75, 4.65),
            (-1.5, p.outside_strut_height),
            (8.0, p.outside_strut_height),
            (8.0, 0.0),
        ])
        .close()
        .extrude(p.wheel_thickness)
        .translate(cq.Vector(p.outer_wheel_x_pos - p.wheel_thickness / 2, 0, 0))
    )

    # Swing clearance: the mating link's outer wheel (r=6 disc around the inner
    # knuckle axis) must rotate freely — nothing past the inner slab face may
    # sit inside that circle. Annular so the knuckle pin itself is spared.
    swing_clearance = (
        cq.Workplane("YZ")
        .circle(p.wheel_outer_rad + 0.363)  # mating wheel r6 + print clearance
        .circle(2.45)
        .extrude(1.95)
        .translate(
            cq.Vector(
                p.inner_wheel_x_pos + p.wheel_thickness / 2,
                p.inner_wheel_y_pos,
                p.wheel_outer_rad,
            )
        )
    )

    base = base.translate(cq.Vector(0, 0, p.base_thickness / 2))
    base = base.cut(swing_clearance)

    # Flex slot through the hook wedge (opens outward: 0.7mm at x=9.6 to 3.8mm
    # at x=10.55) — the relief that lets the snap catch deflect.
    flex_slot = (
        cq.Workplane("XZ")
        .polyline([
            (9.6, 8.11),
            (10.55, 5.64),
            (10.55, 9.43),
            (9.6, 8.79),
        ])
        .close()
        .extrude(3.9)
        .translate(cq.Vector(0, 2.2, 0))  # spans y[-1.7, 2.2]
    )

    # The inner slab (wheel included) tops out at the hook height 10.56 for
    # y > -5.15 — trims the wheel-disc bump above the tower.
    tower_cap = (
        cq.Workplane("XY")
        .box(1.9, 7.9, 2.5, centered=False)
        .translate(cq.Vector(8.45, -5.15, 10.56))
    )

    result = (
        cq.Workplane("XY")
        .union(base)
        .union(inner_wheel)
        .union(outer_wheel)
        .union(arm)
        .cut(socket)
        .cut(swing_clearance)
        .cut(flex_slot)
        .cut(tower_cap)
        .clean()
    ).mirror("YZ", union=True)


    return result
    return swing_clearance

def show():
    """Preview your solid (opaque) over the translucent reference mesh."""
    from cadlib import preview, reference

    refs = [reference.load_reference(r, center="xy") for r in REFERENCES if Path(r).exists()]
    try:
        obj = build(Params())
    except NotImplementedError:
        print("build() not implemented yet — showing reference mesh only.")
        preview.show(*refs, alphas=[0.3] * len(refs))
        return
    preview.show_with_refs(obj, refs)
