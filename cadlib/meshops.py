"""Mesh-space booleans: modify STL meshes with exact CadQuery cutting tools.

OCCT booleans against sewn STL meshes take minutes; manifold3d does the same
cut in milliseconds. Design the tools as exact CadQuery solids, tessellate
them, and do the boolean in mesh space. The result is a mesh (STL-oriented),
returned as a display/exportable compound-of-triangles cq.Shape.
"""

from __future__ import annotations

from pathlib import Path

import cadquery as cq


def _stl_as_trimesh(path: str | Path, center: bool | str = False):
    import trimesh

    mesh = trimesh.load_mesh(str(path))
    if center:
        lo, hi = mesh.bounds
        dx, dy = -(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2
        dz = 0.0 if center == "xy" else -(lo[2] + hi[2]) / 2
        mesh.apply_translation((dx, dy, dz))
    return mesh


def _cq_as_trimesh(shape, tol: float = 0.02):
    import trimesh

    if isinstance(shape, cq.Workplane):
        shape = shape.val()
    verts, tris = shape.tessellate(tol)
    return trimesh.Trimesh(
        vertices=[(v.x, v.y, v.z) for v in verts], faces=tris, process=True
    )


def cut_stl(
    stl_path: str | Path,
    tools,
    center: bool | str = False,
    tol: float = 0.02,
    add=(),
) -> cq.Shape:
    """Modify an STL mesh with CadQuery solids: union `add`, subtract `tools`.

    Returns a triangle-compound Shape (display/STL-export ready).
    `center` matches cadlib.reference frames so overlays line up.
    """
    import trimesh

    from .reference import triangles_to_shape

    base = _stl_as_trimesh(stl_path, center=center)
    # check_volume=False: downloaded STLs are often slightly non-manifold;
    # manifold3d heals them and returns a watertight result anyway.
    if add:
        base = trimesh.boolean.union(
            [base, *[_cq_as_trimesh(a, tol) for a in add]],
            engine="manifold", check_volume=False,
        )
    cutters = [_cq_as_trimesh(t, tol) for t in tools]
    result = trimesh.boolean.difference(
        [base, *cutters], engine="manifold", check_volume=False
    )
    return triangles_to_shape(result.vertices[result.faces])
