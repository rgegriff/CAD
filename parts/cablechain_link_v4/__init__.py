"""Ender 3 cable-chain link (v4.1) — exact replica.

Reproduce the reference STL parametrically, same workflow as the lid replica:
model on top of the translucent overlay, verify with the 6-direction raycast.

Source set: "Ender 3 Cable Chain" (Thing 2920060)
Reference:  references/cableChain_link_v4.1.stl   (24 x 28 x 12 mm)

THIS IS YOURS TO MODEL — `build()` is a stub. Use the overlay + the measure tool;
ask me for exact dimensions, selector help, or a review any time.

Preview:
    1. Start the OCP CAD Viewer (VS Code extension, or `python -m ocp_vscode`).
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


    inner_wheel = (
        cq.Assembly()
        .add(
            cq.Workplane("YZ")
            .cylinder(p.wheel_thickness, p.wheel_outer_rad)
            .translate(
                cq.Vector(
                    p.inner_wheel_x_pos,
                    p.inner_wheel_y_pos,
                    p.wheel_outer_rad
                )
            ),
            name="wheel"
        )
        .add(inner_knuckle, name="knuckle")
        .constrain("wheel@faces@>X", "knuckle@faces@<X", "Plane")
        .solve()
    ).toCompound()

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
            cq.Workplane("XY")
              .box(p.wheel_thickness, 16, p.outside_strut_height)
              .translate((
                p.base_width+p.wheel_thickness/2,
                0,
                p.outside_strut_height/2
              )
            )
        )
        .clean()
        .edges(">X and >Z or >X and <Z").fillet(.422)

    ).mirror("YZ", union=True)


    return result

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
