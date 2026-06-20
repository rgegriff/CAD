"""Tiny assertion helpers for part tests."""

from __future__ import annotations

import cadquery as cq


def _solid(obj):
    return obj.val() if isinstance(obj, cq.Workplane) else obj


def assert_valid_solid(obj):
    """Assert the object is a valid (well-formed) OCCT solid."""
    shape = _solid(obj)
    assert shape.isValid(), "solid is not valid (self-intersecting / non-manifold?)"
    return shape


def bbox_of(obj):
    """Return the OCCT BoundingBox of a Workplane or Shape."""
    return _solid(obj).BoundingBox()


def assert_bbox(obj, *, x=None, y=None, z=None, tol=0.5):
    """Assert bounding-box lengths along given axes match (within tol mm)."""
    bb = bbox_of(obj)
    for axis, expected, actual in (("x", x, bb.xlen), ("y", y, bb.ylen), ("z", z, bb.zlen)):
        if expected is not None:
            assert abs(actual - expected) <= tol, (
                f"bbox {axis}len {actual:.3f} != {expected} (tol {tol})"
            )
