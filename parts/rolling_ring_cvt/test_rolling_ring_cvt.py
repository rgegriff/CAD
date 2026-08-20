"""Geometry verification for the rolling-ring CVT cage.

No reference STL exists (this is an original design), so the tests are
mechanism checks: every body is a valid solid, and the moving parts clear the
static parts across the full steering range via boolean intersection.
"""

import math

import numpy as np
import pytest

from cadlib.testing import assert_valid_solid

from . import (
    FIXED_AZS,
    KNUCKLE_AZS,
    ROD_RPS,
    SLIDER_AZ,
    Params,
    _place_mat,
    animation,
    animation_controls,
    animation_frame,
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
    components,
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


def test_components_is_the_assembled_mechanism():
    """components() drives polyview --components: every body placed in
    assembly position at the demo tilt, plus the vitamins."""
    comps = components(P)
    expected = {"hub_upper", "hub_lower", "collar", "retainer", "slider",
                "foot", "rod_12mm"}
    expected |= {f"knuckle_{az}" for az in KNUCKLE_AZS}
    expected |= {f"623zz_{az}" for az in KNUCKLE_AZS}
    assert set(comps) == expected
    for name, obj in comps.items():
        vol = sum(s.Volume() for s in obj.vals())
        assert vol > 100, f"{name}: implausibly small volume {vol:.1f} mm^3"
    # Placement check: each knuckle's bearing sits on the rod at its azimuth,
    # so knuckle material must appear near that azimuth, not at the origin.
    k = comps["knuckle_90"]
    c = k.val().Center()
    assert c.y > 10, f"knuckle_90 not placed radially (center {c})"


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
    assert abs(psi_max) < 10, "servo tab throw should stay small"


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


def test_collar_slot_tracks_crank_pin():
    """The rotated slot must stay on the tilted pin: angular mismatch at the
    collar wall under the slot's mechanical slack ((slot_w - pin_d)/2)."""
    r_wall = (P.col_rin + P.col_rout) / 2
    slack_deg = math.degrees((P.slot_w - P.pin_d) / 2 / r_wall)
    for theta in (25.0, -25.0, P.max_theta):
        psi = collar_psi(P, theta)
        for az in KNUCKLE_AZS:
            pin = _place_mat(az, theta) @ np.array([0, -P.lever_e, r_wall, 1.0])
            pin_az = math.degrees(math.atan2(pin[1], pin[0]))
            mismatch = ((az + psi - pin_az) + 180) % 360 - 180
            assert abs(mismatch) < slack_deg, (
                f"az={az} theta={theta}: slot misses pin by {mismatch:+.2f} deg")


def test_kinematics_sanity():
    assert abs(P.lead(0.0)) < 1e-9
    assert P.lead(45.0) == pytest.approx(math.pi * P.rod_d, rel=1e-6)
    # 50 deg on a 12 mm rod: ~45 mm/rev — high-lead regime, whip-free.
    assert 40 < P.lead(50.0) < 50


def test_fixed_stations_are_symmetric():
    assert set(FIXED_AZS) == {210, 330}
    assert SLIDER_AZ == 90


# ------------------------------------------------------------- animation

def _apply(T: np.ndarray, v) -> np.ndarray:
    return (T @ np.array([v.x, v.y, v.z, 1.0]))[:3]


def test_animation_contract_shapes():
    """Bodies, controls, and frame transforms agree on names and types."""
    bodies = animation(P)
    assert set(bodies) == set(components(P))
    ctrl = animation_controls(P)
    lo, hi, default = ctrl["theta"]
    assert (lo, hi) == (-P.max_theta, P.max_theta)
    assert lo <= default <= hi
    tf = animation_frame(0.0, {}, P, theta=default)
    assert set(tf) == set(bodies)
    for name, T in tf.items():
        T = np.asarray(T)
        assert T.shape == (4, 4), name
        # rigid: rotation block orthonormal, bottom row homogeneous
        assert np.allclose(T[:3, :3] @ T[:3, :3].T, np.eye(3), atol=1e-9), name
        assert np.allclose(T[3], [0, 0, 0, 1]), name


def test_animation_matches_boolean_placement():
    """The 4x4s reproduce place_radial / collar rotation exactly: transformed
    local body centers land on the components() (assembled) body centers."""
    theta = 25.0
    bodies = animation(P)
    comps = components(P, theta)
    tf = animation_frame(0.0, {}, P, theta=theta)
    for name in bodies:
        if name == "rod_12mm":
            continue  # animation rod carries an extra spin marker
        got = _apply(np.asarray(tf[name]), bodies[name].val().Center())
        want = comps[name].val().Center()
        assert np.allclose(got, [want.x, want.y, want.z], atol=1e-6), name


def test_animation_frame_integrates_lead():
    """Playing at tilt theta, the rod advances 360*RPS deg/s and slides
    lead(theta)*RPS mm/s relative to the cage, accumulating across frames."""
    theta = 30.0
    state: dict = {}
    animation_frame(0.0, state, P, theta=theta)
    T1 = np.asarray(animation_frame(0.1, state, P, theta=theta)["rod_12mm"])
    T2 = np.asarray(animation_frame(0.1, state, P, theta=theta)["rod_12mm"])
    dz = T2[2, 3] - T1[2, 3]
    assert dz == pytest.approx(P.lead(theta) * ROD_RPS * 0.1, abs=1e-9)
    # spin: rotation block advances by 360*RPS*dt degrees about z
    ang1 = math.degrees(math.atan2(T1[1, 0], T1[0, 0]))
    ang2 = math.degrees(math.atan2(T2[1, 0], T2[0, 0]))
    assert (ang2 - ang1) % 360 == pytest.approx(360 * ROD_RPS * 0.1, abs=1e-6)
    # paused (dt=0) leaves the state untouched
    T3 = np.asarray(animation_frame(0.0, state, P, theta=theta)["rod_12mm"])
    assert np.allclose(T3, T2)


def test_travel_direction_satisfies_no_slip():
    """Screw handedness: the rod's surface velocity at each bearing contact
    (circumferential from the spin + axial from the travel) must lie along
    that bearing's rolling direction — the tilted rims allow no sideslip."""
    theta = 30.0
    dt = 0.25
    state: dict = {}
    animation_frame(0.0, state, P, theta=theta)
    z1 = animation_frame(dt, state, P, theta=theta)["rod_12mm"][2, 3]
    z2 = animation_frame(dt, state, P, theta=theta)["rod_12mm"][2, 3]
    omega = 2 * math.pi * ROD_RPS            # rad/s, CCW about +Z as rendered
    v = np.array([0.0, 0.0, (z2 - z1) / dt])  # rod's axial velocity
    for az in KNUCKLE_AZS:
        M = _place_mat(az, theta)
        axis = (M @ np.array([0, 1, 0, 0.0]))[:3]
        contact = (M @ np.array([0, 0, P.r_rod, 1.0]))[:3]
        center = (M @ np.array([0, 0, P.r_brg, 1.0]))[:3]
        roll = np.cross(axis, contact - center)
        surf = np.cross([0, 0, omega], contact) + v
        slip = np.cross(surf, roll)           # 0 iff surf ∥ rolling direction
        assert np.linalg.norm(slip) < 1e-6 * np.linalg.norm(surf) * np.linalg.norm(roll), (
            f"az={az}: bearing sideslips — travel direction fights the tilt")
