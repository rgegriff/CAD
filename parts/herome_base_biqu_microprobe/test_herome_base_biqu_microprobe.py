import numpy as np
import trimesh

from parts.herome_base_biqu_microprobe import (
    Params,
    _posed_probe,
    _slot_centers,
    build,
)


def test_builds_with_pocket_holes_and_domes():
    p = Params()
    probe = _posed_probe(p)
    zt = probe.BoundingBox().zmax
    slot = _slot_centers(probe, zt)[0]

    obj = build(p)
    vs, ts = obj.val().tessellate(0.05)
    m = trimesh.Trimesh(
        vertices=[(v.x, v.y, v.z) for v in vs], faces=ts, process=True
    )
    # same footprint as the source base
    lo, hi = m.bounds
    assert abs((hi[0] - lo[0]) - 41.6) < 0.5
    assert abs((hi[1] - lo[1]) - 51.2) < 0.5

    inside = m.contains(np.array([
        (p.probe_x, p.probe_y, zt - 0.7),                       # pocket open
        (slot.x, slot.y, zt + 2.5),                             # insert hole open
        (slot.x, slot.y, zt + p.insert_depth + 0.8),            # dome cap solid
        (slot.x + p.insert_dia / 2 + 1.5, slot.y, zt + 3.0),    # >=1.6 wall solid
    ]))
    assert list(inside) == [False, False, True, True]
