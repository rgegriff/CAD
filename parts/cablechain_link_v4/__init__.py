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
    # Inner-slab side profile (YZ), measured off the reference mesh by ray-probing:
    # full-height block over the wheel (y -8..-5.4), snap-hook tower flat-topped at
    # z=10.56, then a cantilevered lip with a sloped underside ending at y=1.95.
    hook_profile = [
        (-8.0, 0.0),  # under the wheel centre
        (-1.55, 0.0),  # tower rear, at the floor
        (-1.55, 2.20),  # rear face rises to the lip underside
        (-1.0, 3.32),  # sloped underside of the lip...
        (-0.5, 4.84),
        (1.95, 4.84),  # flat underside out to the lip tip
        (1.95, 10.56),  # lip tip, up to the hook top
        (-5.4, 10.56),  # hook top, back toward the tall block
        (-5.4, 12.0),  # step up to full height
        (-8.0, 12.0),  # block top, back over the wheel centre
    ]
    hook = (
        cq.Workplane("YZ")
        .polyline(hook_profile)
        .close()
        .extrude(p.wheel_thickness)
        .translate(cq.Vector(p.inner_wheel_x_pos - p.wheel_thickness / 2, 0, 0))
    )
    # Seat the knuckle's <X face onto wheel_1's >X face (what the assembly
    # "Plane" constraint was doing), then union everything into one solid.
    knuckle_seated = inner_knuckle.translate(
        wheel_1.faces(">X").val().Center() - inner_knuckle.faces("<X").val().Center()
    )
    inner_wheel = wheel_1.union(hook).union(knuckle_seated)

    outer_wheel = (
        cq.Workplane("YZ")
        .cylinder(p.wheel_thickness, p.wheel_outer_rad)
    )
    dx = outer_wheel.faces("<X").val().Center().x - inner_knuckle.faces("<X").val().Center().x
    outer_wheel = outer_wheel.cut(outer_knuckle.translate((dx,0,0))).translate(
        cq.Vector(
            p.outer_wheel_x_pos,
            p.outer_wheel_y_pos,
            p.wheel_outer_rad
        )
    )

    #4.581


    result = (cq.Workplane("XY")
        .union(
            base.translate(
                cq.Vector(0, 0, p.base_thickness/2)
            ),
        )
        .union(inner_wheel)
        .union(outer_wheel)
        .union(
            # Outer-slab arm (YZ profile, measured off the reference): front ramp
            # tapering from the tip at y=-5.75 up to a flat top at 5.5, running
            # rearward until the outer wheel disk absorbs it.
            cq.Workplane("YZ")
            .polyline([
                (-5.75, 0.0),
                (-5.0, 0.38), (-4.5, 0.64), (-4.0, 1.04), (-3.5, 1.45),
                (-3.0, 2.05), (-2.5, 2.77), (-2.0, 3.82), (-1.75, 4.65),
                (-1.5, p.outside_strut_height),
                (8.0, p.outside_strut_height),  # runs under the disk to its bottom tangent
                (8.0, 0.0),
            ])
            .close()
            .extrude(p.wheel_thickness)
            .translate(cq.Vector(p.outer_wheel_x_pos - p.wheel_thickness / 2, 0, 0))
        )
        .clean()
        .edges(">X and >Z or >X and <Z").fillet(.422)

    ).mirror("YZ", union=True)


    return result
    #return inner_wheel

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
