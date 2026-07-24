import numpy as np

from cadlib.fitting import fit_circle, fit_polyline


def test_fit_circle_recovers_radius():
    a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    pts = np.c_[3.0 + 2.06 * np.cos(a), -1.0 + 2.06 * np.sin(a)]
    cx, cy, r, err = fit_circle(pts)
    assert abs(cx - 3.0) < 1e-6 and abs(cy + 1.0) < 1e-6
    assert abs(r - 2.06) < 1e-6 and err < 1e-6


def test_fit_polyline_finds_fillet_arc():
    # an L-path whose corner is a true r=1.5 fillet, densely sampled
    r = 1.5
    a = np.linspace(-np.pi / 2, 0, 25)          # quarter arc, center (8.5, 1.5)
    arc = np.c_[8.5 + r * np.cos(a), 1.5 + r * np.sin(a)]
    leg1 = np.c_[np.linspace(0, 8.5, 30), np.zeros(30)]
    leg2 = np.c_[np.full(30, 10.0), np.linspace(1.5, 10, 30)]
    p = np.vstack([leg1, arc, leg2])

    segs = fit_polyline(p, tol=0.02)
    arcs = [s for s in segs if s[0] == "arc"]
    lines = [s for s in segs if s[0] == "line"]
    assert len(arcs) == 1, segs
    _, _, _, _, center, radius, sweep = arcs[0]
    assert abs(radius - r) < 0.05
    assert abs(abs(sweep) - 90) < 8
    assert np.allclose(center, (8.5, 1.5), atol=0.05)
    assert len(lines) == 2


def test_fit_polyline_straight_stays_lines():
    # a plain rectangle must not sprout giant-radius fake arcs
    p = np.array([[x, 0.0] for x in np.linspace(0, 10, 40)]
                 + [[10.0, y] for y in np.linspace(0.25, 5, 20)])
    segs = fit_polyline(p, tol=0.02)
    assert all(s[0] == "line" for s in segs), segs
