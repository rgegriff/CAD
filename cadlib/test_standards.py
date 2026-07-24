import numpy as np

from cadlib.holes import Hole
from cadlib.standards import classify_hole, match_patterns


def _hole(u, v, r, axis="Z", status="THROUGH"):
    h = Hole(axis_name=axis, axis=np.array([0.0, 0, 1]),
             perp=np.array([float(u), float(v), 0.0]))
    h.samples = [(0.0, r), (5.0, r)]
    h.status = status
    return h


def test_m3_insert_beats_clearance_for_blind_o41():
    claims = classify_hole(2.06, "BLIND", 6.3, top_n=3)
    assert claims and "M3 heat-set insert" in claims[0].label
    assert claims[0].confidence > 0.7


def test_m3_clearance_for_through_o33():
    claims = classify_hole(1.65, "THROUGH", 11.0)
    assert claims and "M3" in claims[0].label and "clearance" in claims[0].label


def test_nema17_from_three_corners():
    holes = [_hole(-18.5, -8.575, 1.67), _hole(12.5, -8.575, 1.67),
             _hole(12.5, 22.425, 1.65), _hole(-19.0, -19.575, 1.65)]
    claims = match_patterns(holes)
    assert claims, "no pattern found"
    top = claims[0]
    assert top.label == "NEMA17 motor" and top.confidence > 0.6
    assert "3/4" in top.detail
    # the reported center must be the FULL rect's center
    assert "(-3.00, 6.93)" in top.detail or "(-3.00, 6.92)" in top.detail


def test_pi_pattern_full_rect():
    holes = [_hole(x, y, 1.35) for x in (0, 58) for y in (0, 49)]
    claims = match_patterns(holes)
    assert claims and claims[0].label == "Raspberry Pi B-size"
    assert claims[0].confidence > 0.8 and "4/4" in claims[0].detail
