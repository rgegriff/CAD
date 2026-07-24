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


def test_arc_mid_is_angular_midpoint():
    # mid must sit on the circle halfway around the sweep, never near an end
    r = 5.0
    a = np.linspace(0, np.pi, 60)
    p = np.c_[r * np.cos(a), r * np.sin(a)]
    segs = fit_polyline(p, tol=0.02)
    arcs = [s for s in segs if s[0] == "arc"]
    assert arcs, segs
    _, start, mid, end, c, radius, _ = arcs[0]
    d_ends = min(np.hypot(mid[0] - q[0], mid[1] - q[1]) for q in (start, end))
    assert d_ends > 0.5 * radius        # well away from both endpoints
    assert abs(np.hypot(mid[0] - c[0], mid[1] - c[1]) - radius) < 0.05


def test_truncated_tip_does_not_fit_one_wild_arc():
    # a round tip chopped flat, with the flat sampled only at its corners
    # (like a section through triangle edges): must NOT come back as one
    # arc bulging past the flat
    r, ymax = 6.0, 5.47
    a1 = np.linspace(np.radians(245), np.radians(114), 40)   # left+bottom arc
    arc_pts = np.c_[r * np.cos(a1), r * np.sin(a1)]
    x_cap = np.sqrt(r**2 - ymax**2)
    p = np.vstack([arc_pts, [[x_cap, ymax]], [[8.0, ymax]], [[8.0, -8.0]]])
    segs = fit_polyline(p, tol=0.08)
    top = max(max(s[1][1], s[2][1]) for s in segs if s[0] == "line")
    arc_bulge = max((s[4][1] + s[5] for s in segs if s[0] == "arc"), default=-99)
    for s in segs:
        if s[0] == "arc":
            assert s[2][1] <= ymax + 0.3, f"arc mid bulges past the flat: {s}"
    assert top <= 8.0 + 1e-6 and arc_bulge > 0   # sanity: we did fit an arc


def test_fit_polyline_straight_stays_lines():
    # a plain rectangle must not sprout giant-radius fake arcs
    p = np.array([[x, 0.0] for x in np.linspace(0, 10, 40)]
                 + [[10.0, y] for y in np.linspace(0.25, 5, 20)])
    segs = fit_polyline(p, tol=0.02)
    assert all(s[0] == "line" for s in segs), segs
