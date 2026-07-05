import numpy as np
import trimesh

from parts.herome_base_biqu_microprobe import Params, build


def test_builds_watertight_with_cuts():
    p = Params()
    obj = build(p)
    vs, ts = obj.val().tessellate(0.05)
    m = trimesh.Trimesh(
        vertices=[(v.x, v.y, v.z) for v in vs], faces=ts, process=True
    )
    # same footprint as the source base
    lo, hi = m.bounds
    assert abs((hi[0] - lo[0]) - 41.6) < 0.5
    assert abs((hi[1] - lo[1]) - 51.2) < 0.5

    # pocket is open, insert holes are open, bosses are solid
    inside = m.contains(np.array([
        [9.66, -13.0, 26.5],   # pocket
        [8.46, -12.0, 29.0],   # insert hole R
        [-8.46, -12.0, 29.0],  # insert hole L
        [8.46, -12.0, 32.6],   # boss above hole R
    ]))
    assert list(inside) == [False, False, False, True]
