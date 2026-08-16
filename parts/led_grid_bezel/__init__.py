"""led_grid_bezel — front grid/bezel for a 16x16 WS2812B flexible panel.

The panel: 160x160mm, 16x16 pixels on a 10mm pitch (5mm LED + 5mm gap),
outermost LEDs 2.5mm from the panel edge. LEDs stand ~1.2mm off the face.

The bezel sits over the LED face with one square aperture per pixel, so
every window position derives from `pitch` and `n` — nothing is placed by
hand. Construction below the fold is yours.

Preview:  python -m parts.led_grid_bezel
"""

from __future__ import annotations

from dataclasses import dataclass

import cadquery as cq


@dataclass
class Params:
    # The panel (measured — these four lock the layout)
    n: int = 16            # pixels per side
    pitch: float = 10.0      # LED center-to-center; 16 * 10 = 160 exactly
    led: float = 5.0         # LED package width
    panel: float = 160.0     # panel edge length
    led_depth: float = 1.2   # how far LEDs stand off the panel face

    # The bezel (yours to tune)
    aperture: float = 5.6    # window per pixel: led + fit clearance
    grid_t: float = 2.0      # bezel thickness (also the light-well depth)
    border: float = 4.0      # extra material beyond the panel edge
    chamfer: float = 1.0     # 45deg flare around each aperture, front face (0 = off)


# ---------------------------------------------------------------------------
# CONSTRUCTION (yours)
# ---------------------------------------------------------------------------
# The shape: a plate (panel + 2*border) square, with an n x n field of
# square apertures on the pitch grid, centered on the plate.
#
# Ops worth knowing for this one:
#   .rarray(xSpacing, ySpacing, xCount, yCount)  — pushes a grid of points
#       onto the workplane stack; whatever you sketch next (.rect, .circle)
#       is drawn once at EACH point. Centered on the workplane origin.
#   .cutThruAll() / .cutBlind(-depth)            — cut the sketched wires.
#
# So the whole pixel field is one chained expression. No loops needed.


def build(p: Params | None = None) -> cq.Workplane:
    p = p or Params()
    side = p.panel + 2 * p.border
    panel = (
        cq.Workplane("XY")
        .box(side, side, 0.3, centered=(True, True, False))
        .faces(">Z")
        .workplane()
        .rarray(p.pitch, p.pitch, p.n, p.n)
        .circle(0.5)
        .cutThruAll()
    ).translate((0,0,p.grid_t))
    # Booleans against 256 separate cutters are what made n=16 crawl (~56s).
    # Punching the apertures in the 2D sketch and extruding the already-holed
    # face is near-free, and the chamfer is a tapered cut instead of a
    # 1024-edge chamfer op. Same solid to the digit, ~5s at n=16.
    sk = (
        cq.Sketch()
        .rect(side, side)
        .rarray(p.pitch, p.pitch, p.n, p.n)
        .rect(p.aperture, p.aperture, mode="s")
    )
    bezel = cq.Workplane("XY").placeSketch(sk).extrude(p.grid_t)
    if p.chamfer:
        flare = p.aperture + 2 * p.chamfer
        bezel = (
            bezel.faces("<Z")
            .workplane()
            .rarray(p.pitch, p.pitch, p.n, p.n)
            .rect(flare, flare)
            .cutBlind(-p.chamfer, taper=45)
        )
    return bezel.union(panel)


def show():
    from cadlib import preview

    try:
        preview.show(build())
    except NotImplementedError as e:
        print(f"[led_grid_bezel] {e}")


if __name__ == "__main__":
    show()
