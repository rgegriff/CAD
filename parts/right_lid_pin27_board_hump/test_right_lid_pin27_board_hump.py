import pytest

from cadlib import testing
from parts.right_lid_pin27_board_hump import Params, build


def test_builds_valid():
    try:
        obj = build(Params())
    except NotImplementedError:
        pytest.skip("build() not implemented yet")
    testing.assert_valid_solid(obj)
    # As you model, tighten these up, e.g.:
    # testing.assert_bbox(obj, x=131, y=130, tol=1.0)
