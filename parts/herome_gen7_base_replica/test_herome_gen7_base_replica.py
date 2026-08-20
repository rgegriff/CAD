import numpy as np
import trimesh

from cadlib.testing import assert_bbox, assert_valid_solid
from parts.herome_gen7_base_replica import FACE_D, Params, _fan, build


def test_replica_envelope_and_features():
    p = Params()
    obj = build(p)
    assert_valid_solid(obj)
    # same envelope as the kit STL (41.64 x 51.22 x 38.52)
    assert_bbox(obj, x=41.64, y=51.22, z=38.52, tol=0.1)

    vs, ts = obj.val().tessellate(0.05)
    m = trimesh.Trimesh(
        vertices=[(v.x, v.y, v.z) for v in vs], faces=ts, process=True
    )

    corner = _fan(16, 19.539, FACE_D - 3)      # inside a fan-corner insert hole
    core = _fan(0, 35.72, FACE_D - 3)          # inside the hub fairing
    quadrant = _fan(13, 45.0, FACE_D - 2)      # open air between grille bars
    inside = m.contains(np.array([
        tuple(_fan(0, 35.72, FACE_D - 0.5)),   # hub face is solid
        (corner.x, corner.y, corner.z),        # insert hole is open
        (core.x, core.y, core.z),              # core is solid
        (quadrant.x, quadrant.y, quadrant.z),  # bell quadrant is open air
        (7, -15, 46.97),                       # hex-key well pierces the core
        (0, -10, 30),                          # splitter rib foot is solid
        (0, 10, 35),                           # hotend arch is open
        (15, -3.925, 62.8),                    # top counterbore is open
        (16, 17.71, 38.02),                    # obround slot is open
        (18.7, -11, 30),                       # side window is open
        (20.4, 23, 40),                        # outboard wing is solid
        (11, -16.593, 27),                     # bottom insert hole is open
        # ball-capped drills: just past each hole end, inside the ball tip
        (11, -16.593, 30.92 + p.min_external_wall - 0.3),
        (11.15 - p.min_external_wall + 0.3, -10.894, 35.32),
        (16, 23, 38),                          # rear column is solid
        (12.9, 23, 38),                        # inner-arch wing band is solid
        (12.9, 15, 38),                        # ...but ends before the holes
        (0, 1.0, 36.3),                        # arch ball scoops below equator
    ]))
    assert list(inside) == [
        True, False, True, False, False, True, False,
        False, False, False, True, False, True, True, True,
        True, False, False,
    ]
