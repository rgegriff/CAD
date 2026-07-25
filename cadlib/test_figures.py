import numpy as np
import pytest

from cadlib.figures import Figure, bow, const, declare, emit, knots, parameterize, ramp


def test_declare_cone_builds_frustum_volume():
    fig = declare("cone", section="circle", t=(0.0, 10.0), r=ramp(10.0, 5.0))
    solid = fig.build()
    want = np.pi / 3 * 10 * (100 + 50 + 25)
    assert abs(solid.Volume() - want) / want < 0.01


def test_declare_roundrect_prism_volume():
    fig = declare("prism", section="roundrect", t=(0.0, 20.0),
                  w=const(8.0), h=const(6.0), corner_r=const(1.0))
    solid = fig.build()
    want = 20 * (8 * 6 - (4 - np.pi) * 1.0)
    assert abs(solid.Volume() - want) / want < 0.01


def test_build_left_handed_frame():
    # the gen7 fan frame: v is NOT n x u — build must honor the triad as given
    fig = declare("cone", section="circle", t=(0.0, 10.0), r=ramp(10.0, 5.0))
    solid = fig.build(u=(1, 0, 0), v=(0, 1, 0), n=(0, 0, -1))
    bb = solid.BoundingBox()
    assert bb.zmax < 0.5 and bb.zmin < -9.5
    want = np.pi / 3 * 10 * (100 + 50 + 25)
    assert abs(solid.Volume() - want) / want < 0.01


def test_drifting_path_shifts_centers():
    fig = declare("cylinder on drifting path", section="circle", t=(0.0, 10.0),
                  r=const(2.0), cu=ramp(0.0, 5.0))
    bb = fig.build().BoundingBox()
    assert bb.xmin == pytest.approx(-2.0, abs=0.1)
    assert bb.xmax == pytest.approx(7.0, abs=0.1)


def test_knots_and_bow_evaluate():
    fig = declare("wedge", section="circle", t=(0.0, 10.0),
                  r=knots((0, 4.0), (6, 4.0), (10, 1.0)),
                  cv=bow((0, 0.0), (5, 1.0), (10, 0.0)))
    r, cv = fig.curves["r"], fig.curves["cv"]
    assert r.value(3) == pytest.approx(4.0)
    assert r.value(8) == pytest.approx(2.5)
    assert cv.value(5) == pytest.approx(1.0)
    assert cv.value(0) == pytest.approx(0.0, abs=1e-6)


def test_emit_round_trips():
    rng = np.random.default_rng(7)
    ts = np.arange(-30.0, -14.0, 1.0)
    rows = [dict(t=t, w=21.0 + 1.1 * (t + 30), h=20.0, corner_r=1.5,
                 cu=0.0, cv=35.0 - 0.1 * (t + 30) + rng.normal(0, 0.01))
            for t in ts]
    fig = parameterize(rows)
    src = emit(fig, "CORE")
    ns = {"declare": declare, "const": const, "ramp": ramp,
          "knots": knots, "bow": bow}
    exec(src, ns)
    clone = ns["CORE"]
    assert isinstance(clone, Figure)
    for t in (-30.0, -22.5, -15.0):
        for col in ("w", "h", "corner_r", "cu", "cv"):
            assert clone.curves[col].value(t) == pytest.approx(
                fig.curves[col].value(t), abs=0.05), (col, t)


def test_circle_row_in_roundrect_track_still_lofts():
    # gen7's core island: one near-circular station inside a roundrect
    # track. The old corner_r=0 fallback made a sharp 4-edge wire among
    # rounded ones and OCCT refused the loft; a circle is corner_r=r.
    table = [(0.0, "roundrect", 21.7, 22.5, 10.8, 0.0, 0.0),
             (1.0, "circle", 10.5, 0.0, 0.0),
             (2.0, "roundrect", 20.3, 20.9, 10.1, 0.0, 0.0),
             (3.0, "roundrect", 18.4, 20.4, 9.1, 0.0, 0.0)]
    fig = parameterize(table)
    rc = fig.curves["corner_r"]
    assert rc.value(1.0) == pytest.approx(10.5, abs=0.5)
    assert fig.build().Volume() > 100


def test_parameterized_table_builds_like_the_table():
    # a fitted figure's loft should hold the volume of the raw-table loft
    fig = declare("cone", section="circle", t=(0.0, 12.0), r=ramp(9.0, 3.0),
                  cv=ramp(0.0, 4.0))
    table = [dict(t=t, r=9.0 - 0.5 * t, cv=t / 3) for t in np.linspace(0, 12, 13)]
    refit = parameterize(table)
    v0, v1 = fig.build().Volume(), refit.build().Volume()
    assert abs(v0 - v1) / v0 < 0.02
