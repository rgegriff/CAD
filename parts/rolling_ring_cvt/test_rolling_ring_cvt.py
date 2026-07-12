"""Geometry verification for the rolling-ring CVT cage.

No reference STL exists (this is an original design), so the tests are
mechanism checks: every body is a valid solid, and the moving parts clear the
static parts across the full steering range via boolean intersection.
"""

import math

import pytest

from cadlib.testing import assert_valid_solid

from . import (
    FIXED_AZS,
    KNUCKLE_AZS,
    SLIDER_AZ,
    Params,
    bearing_vitamin,
    build,
    build_collar,
    build_foot,
    build_hub_lower,
    build_hub_upper,
    build_knuckle,
    build_retainer,
    build_slider,
    collar_psi,
    overlap_volume,
    place_radial,
    rod_vitamin,
)

P = Params()
TOL = 1e-3  # mm^3 — boolean noise floor


@pytest.fixture(scope="module")
def hub():
    return build_hub_upper(P).union(build_hub_lower(P))


@pytest.fixture(scope="module")
def knuckle():
    return build_knuckle(P)


def test_all_bodies_are_valid_solids():
    for name, builder in [
        ("hub_upper", build_hub_upper),
        ("hub_lower", build_hub_lower),
        ("knuckle", build_knuckle),
        ("collar", build_collar),
        ("retainer", build_retainer),
        ("slider", build_slider),
        ("foot", build_foot),
    ]:
        obj = builder(P)
        assert_valid_solid(obj)
        vol = sum(s.Volume() for s in obj.vals())
        assert vol > 100, f"{name}: implausibly small volume {vol:.1f} mm^3"


def test_print_plate_builds():
    plate = build(P)
    assert plate.val() is not None


def test_knuckle_swings_clear_of_hub(hub, knuckle):
    """Full steering range, all three stations, no contact with the cage."""
    for az in KNUCKLE_AZS:
        for theta in (0.0, P.max_theta, -P.max_theta):
            k = place_radial(knuckle, az, theta)
            v = overlap_volume(k, hub)
            assert v < TOL, f"knuckle az={az} theta={theta}: hits hub ({v:.3f} mm^3)"


def test_bearing_swings_clear(hub, knuckle):
    """The 623ZZ clears both the cage and its own clevis at all tilts."""
    for az in KNUCKLE_AZS:
        for theta in (0.0, P.max_theta, -P.max_theta):
            b = bearing_vitamin(P, az, theta)
            assert overlap_volume(b, hub) < TOL, f"bearing az={az} theta={theta} vs hub"
            k = place_radial(knuckle, az, theta)
            assert overlap_volume(b, k) < TOL, f"bearing az={az} theta={theta} vs knuckle"


def test_knuckle_clears_rod(knuckle):
    """Only the bearing touches the rod — the clevis head never does."""
    rod = rod_vitamin(P)
    for theta in (0.0, P.max_theta, -P.max_theta):
        for az in KNUCKLE_AZS:
            k = place_radial(knuckle, az, theta)
            assert overlap_volume(k, rod) < TOL, f"az={az} theta={theta}"


def test_collar_clears_everything(hub, knuckle):
    """Collar spins its full tracking range without touching cage or levers."""
    collar = build_collar(P)
    psi_max = collar_psi(P, P.max_theta)
    for theta in (0.0, P.max_theta, -P.max_theta):
        psi = collar_psi(P, theta)
        c = collar.rotate((0, 0, 0), (0, 0, 1), psi)
        assert overlap_volume(c, hub) < TOL, f"collar psi={psi:.2f} vs hub"
        for az in KNUCKLE_AZS:
            k = place_radial(knuckle, az, theta)
            assert overlap_volume(c, k) < TOL, f"collar vs knuckle az={az} theta={theta}"
    assert psi_max < 10, "servo tab throw should stay small"


def test_retainer_captures_but_clears(hub):
    retainer = build_retainer(P)
    collar = build_collar(P)
    assert overlap_volume(retainer, collar) < TOL
    assert overlap_volume(retainer, hub) < TOL
    # Retention: the ring's annulus must actually overlap the collar wall in
    # radius (otherwise it retains nothing).
    assert P.ret_rout > P.col_rin + 1.0


def test_slider_clears_channel(hub, knuckle):
    slider = build_slider(P)
    assert overlap_volume(slider, hub) < TOL
    k = place_radial(knuckle, SLIDER_AZ, 0.0)
    # Trunnion rides inside the slider bore: no interference at nominal.
    assert overlap_volume(slider, k) < TOL


def test_pin_stays_inside_slot_band():
    """Crank-pin excursion (z = e*cos(theta)) stays inside the collar slots
    with at least a pin radius of margin, across the steering range."""
    z_hi = P.lever_e  # theta = 0
    z_lo = P.lever_e * math.cos(math.radians(P.max_theta))
    margin = P.pin_d / 2
    assert P.slot_z0 + margin < z_lo, "slot starts too high"
    assert P.slot_z1 - margin > z_hi, "slot ends too low"
    # Pin tip stays inside the collar wall; slot is wider than the pin.
    assert P.pin_r1 < P.col_rout
    assert P.slot_w > P.pin_d + 0.2


def test_kinematics_sanity():
    assert abs(P.lead(0.0)) < 1e-9
    assert P.lead(45.0) == pytest.approx(math.pi * P.rod_d, rel=1e-6)
    # 50 deg on a 12 mm rod: ~45 mm/rev — high-lead regime, whip-free.
    assert 40 < P.lead(50.0) < 50


def test_fixed_stations_are_symmetric():
    assert set(FIXED_AZS) == {210, 330}
    assert SLIDER_AZ == 90
