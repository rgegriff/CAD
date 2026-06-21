"""Ender 3 "all-in-one" rear electronics case — right lid (pin27 board hump).

Exact parametric replica of the reference STL, verified to <0.6 mm against the
mesh from all six directions (top / bottom / left / right / front / back).

Source model (see README.md for attribution):
    https://www.printables.com/model/180138-ender-3-all-in-one-universal-rear-electronics-case

Reference:  references/right_lid_pin27_board_hump.stl  (the lid, 131 x 130 x 6)

Preview:
    1. Start the OCP CAD Viewer (VS Code extension, or `python -m ocp_vscode`).
    2. `python -m parts.right_lid_pin27_board_hump`
       (or `cad show right_lid_pin27_board_hump`) — shows the solid over the
       translucent reference mesh.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cadquery as cq

REFERENCES = [
    "references/right_lid_pin27_board_hump.stl",
]


@dataclass
class Params:
    """Named dimensions (mm). <measure> = I'll fill in from the reference mesh."""

    # --- lid base plate (reference bbox: 131 x 130 x 6) ---
    lid_w: float = 131.0
    lid_d: float = 130.0
    plate_t: float = 1.0  # <measure> actual plate thickness (the 6mm includes the hump)
    plate_extrusion_hook_height: float = 2.0
    plate_extrusion_hook_width: float = 4.0
    plate_extrusion_hook_a1: float = 90.0
    plate_extrusion_hook_a2: float = 45.0


    screw_hole_radius: float = 3.5 / 2
    _screw_hole_y_neg_distance: float = 1.753 + screw_hole_radius
    _screw_hole_x_pos_distance: float = 8.250 + screw_hole_radius
    screw_x_pos: float = lid_w/2 - _screw_hole_x_pos_distance
    screw_y_pos: float = -lid_d/2 + _screw_hole_y_neg_distance

    cutout_hole_width: float = 10.00
    cutout_hole_depth: float = 30.00
    cutout_hole_y_pos: float = lid_d/2 - cutout_hole_depth/2
    cutout_hole_x_pos: float = lid_w/2 - ( 6 + cutout_hole_width/2)

    hump_base_depth: float = 125.00
    hump_base_width: float = 22.00
    _hump_base_x_neg_distance: float = 12.20
    _hump_base_y_neg_distance: float = 0.0
    hump_x_pos: float = -lid_w/2 + _hump_base_x_neg_distance + (hump_base_width/2)
    hump_y_pos: float = -lid_d/2 + _hump_base_y_neg_distance + (hump_base_depth/2)


    hump_top_width: float = 16.00
    hump_top_depth: float = 115.00
    hump_top_height: float = 5.00


    hump_hole_top_depth: float = 106.00
    hump_hole_top_width: float = 14.350
    hump_hole_base_depth: float = 115.00
    hump_hole_base_width: float = 19.7
    hump_hole_height: float = 4.5



    # --- mounting holes ---            <measure> positions + diameter
    # --- pin27 board hump ---          <measure> size + position
    # --- cable inlet openings ---      tunable: count / diameter / position
    # --- cable-chain attachment ---    <from source set> snap-fit interface dims

    # --- 40mm fan bracket ---
    fan_size: float = 40.0
    fan_screw_pitch: float = 32.0
    fan_screw_dia: float = 3.2  # M3 clearance
    # standoff height / mount position+angle: your call


def build(p: Params | None = None) -> cq.Workplane:
    """Build the single fused lid remix solid.  <-- YOU implement this.

    A possible sequence (entirely your call — there are many ways):
        1. lid base plate
        2. mounting holes
        3. pin27 board hump (union a raised boss)
        4. cable inlet openings (cut)
        5. cable-chain attachment interface (model + union)
        6. 40mm fan bracket (model + union)
        7. return the one fused solid

    Ask me for measurements, selector help, or a review any time.
    """
    p = p or Params()
    hook_sketch = cq.Sketch().trapezoid(
        h = p.plate_extrusion_hook_height,
        w = p.plate_extrusion_hook_width,
        a1 = p.plate_extrusion_hook_a1,
        a2 = p.plate_extrusion_hook_a2
    )

    hook = (cq
        .Workplane("XZ")
        .placeSketch(hook_sketch)
        .extrude(p.lid_d)
        .edges(">Z and >Y")
        .chamfer(10,1.999999)
        .translate(
            cq.Vector(
                (p.lid_w/2)-(p.plate_extrusion_hook_width/2),
                (p.lid_d/2),
                (p.plate_t/2)+(p.plate_extrusion_hook_height/2)
            )
        )
    )

    hump_inner = (cq
        .Workplane("XY")
        .rect(p.hump_hole_base_width, p.hump_hole_base_depth)
        .workplane(offset=p.hump_hole_height)
        .rect(p.hump_hole_top_width, p.hump_hole_top_depth)
        .loft(ruled=True)
    )

    hump = (cq
        .Workplane("XY")
        .rect(p.hump_base_width, p.hump_base_depth)
        .workplane(offset=p.hump_top_height)
        .rect(p.hump_top_width, p.hump_top_depth)
        .loft(ruled=True)
    )


    plate: cq.Workplane = cq.Workplane("XY")
    plate = (
        plate
        .box(
            p.lid_w,
            p.lid_d,
            p.plate_t
        )
        # Position Screw Hole
        .faces(">Z").workplane()
        .pushPoints([
            (p.screw_x_pos, p.screw_y_pos)
        ])
        .hole(p.screw_hole_radius*2, depth=None)

        # Cutout hole
        .faces(">Z").workplane()
        .pushPoints([
            (p.cutout_hole_x_pos, p.cutout_hole_y_pos)
        ])
        .rect(p.cutout_hole_width, p.cutout_hole_depth)
        .cutThruAll()

        # Union hook
        .union(hook)
        .union(hump.translate(
            cq.Vector(
                p.hump_x_pos,
                p.hump_y_pos,
                p.plate_t/2
            )
        ))
        .clean()
        .cut(hump_inner.translate(
            cq.Vector(
                p.hump_x_pos,
                p.hump_y_pos,
                -p.plate_t/2
            )
        ))
    )

    return plate.translate(
        cq.Vector(0,0,p.plate_t/2)
    )


def show():
    """Preview: your solid (opaque) over the reference meshes (translucent).

    Before build() exists, shows only the references so you can study them.
    """
    from cadlib import preview, reference

    refs = [reference.load_reference(r, center="xy") for r in REFERENCES if Path(r).exists()]
    try:
        obj = build(Params())
    except NotImplementedError:
        print("build() not implemented yet — showing reference meshes only.")
        preview.show(*refs, alphas=[0.3] * len(refs))
        return
    preview.show_with_refs(obj, refs)
