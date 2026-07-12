import numpy as np
import trimesh

from parts.herome_skirt_biqu_microprobe import Params, build, probe_silhouette
from parts.herome_base_biqu_microprobe import Params as BaseParams, _posed_probe
from cadlib import meshops


def test_channel_clears_probe_keeps_screws():
    p = Params()
    obj = build(p)
    vs, ts = obj.val().tessellate(0.05)
    m = trimesh.Trimesh(
        vertices=[(v.x, v.y, v.z) for v in vs], faces=ts, process=True
    )
    # same envelope as the source skirt, posed: 35 x 45.03, z 17.32..24.92
    lo, hi = m.bounds
    assert abs((hi[0] - lo[0]) - 35.0) < 0.5
    assert abs((hi[1] - lo[1]) - 45.03) < 0.5
    assert abs(hi[2] - 24.92) < 0.1

    # channel hugs the body: flange-wide (+-10.96) would be an over-cut
    x0, y0, x1, y1 = probe_silhouette(p)
    assert (x1 - x0) < 14.0, f"channel too wide (flange leak?): {x1 - x0:.1f}"
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    inside = m.contains(np.array([
        (cx, cy, 23.7),          # channel through the plate: open
        (cx, cy, 20.0),          # channel through the tower band: open
        (0.0, -3.0, 23.7),       # block/JST extension through the plate: open
        (0.0, 1.5, 23.7),        # web between channel and nozzle cutout: solid
        (14.0, -16.59, 23.7),    # plate outboard of the right screw: solid
        (-14.0, -16.59, 23.7),   # plate outboard of the left screw: solid
        (-8.46, -11.0, 23.0),    # screw-head hole through the plate: open
        (8.46, -11.0, 23.0),     # (both sides)
    ]))
    assert list(inside) == [False, False, False, True, True, True,
                            False, False]

    # flange relief: the top-face opening (inside the relief band, z>24.12)
    # is measurably larger than the opening below it. Sum of |loop areas|
    # grows with the hole (outer boundary is identical at both heights).
    def loop_area_sum(z):
        sec = m.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        total = 0.0
        for ent in sec.entities:
            pts = sec.vertices[ent.points][:, :2]
            x, y = pts[:, 0], pts[:, 1]
            total += abs(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) / 2)
        return total

    # ~8.8mm^2: the relief adds only what channel + head holes don't already open
    assert loop_area_sum(24.5) - loop_area_sum(23.5) > 5.0, "flange relief missing"

    # probe (body AND connector block) fully clears the cut skirt
    probe = meshops._cq_as_trimesh(_posed_probe(BaseParams()), 0.05)
    inter = trimesh.boolean.intersection(
        [m, probe], engine="manifold", check_volume=False
    )
    vol = 0.0 if inter is None or not len(inter.faces) else inter.volume
    assert vol < 1.0, f"probe still intersects skirt: {vol:.1f} mm^3"
