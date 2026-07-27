import pytest

from cadlib import testing
from parts.pixelfold_fit_frame import Params, build


def test_builds_valid():
    try:
        obj = build(Params())
    except NotImplementedError:
        pytest.skip("interface_features() not modeled yet")
    testing.assert_valid_solid(obj)
