import numpy as np
import trimesh

from parts.herome_topcap_biqu_microprobe import Params, build


def test_bore_cut_through_slab():
    obj = build(Params())
    vs, ts = obj.val().tessellate(0.05)
    m = trimesh.Trimesh(
        vertices=[(v.x, v.y, v.z) for v in vs], faces=ts, process=True
    )
    # same envelope as the source cap, posed: 40 x 22.31 x 17.46
    lo, hi = m.bounds
    assert abs((hi[0] - lo[0]) - 40.0) < 0.5
    assert abs((hi[1] - lo[1]) - 22.31) < 0.5
    assert abs((hi[2] - lo[2]) - 17.46) < 0.5
    # slab spans z 63.44..68.50 in the assembly frame
    assert abs(hi[2] - 68.50) < 0.1

    inside = m.contains(np.array([
        (0.0, -5.5, 66.0),    # bore center: open through the slab
        (0.0, -8.4, 66.0),    # bore front edge region: open
        (0.0, 2.0, 66.0),     # slab behind the bore: still solid
        (-15.0, -3.93, 66.0), # screw clearance hole: open (stock feature)
        (-10.0, -3.93, 66.0), # slab between screw and bore: solid
    ]))
    assert list(inside) == [False, False, True, False, True]
