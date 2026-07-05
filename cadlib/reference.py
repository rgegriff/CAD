"""Load STLs as *reference* geometry for the remodel workflow.

We are not doing mesh booleans — STLs are imported only to look at and measure
against while you model exact B-rep solids on top.

The STL is rebuilt as a compound of real triangular faces so the OCP CAD Viewer
can tessellate and display it (a triangulation-only face renders as nothing).
"""

from __future__ import annotations

import struct
from pathlib import Path

import cadquery as cq


def _read_triangles(path: str | Path) -> list[tuple]:
    """Parse an STL (ASCII or binary) into a list of (a, b, c) point triples."""
    data = Path(path).read_bytes()
    is_ascii = data[:5] == b"solid" and b"facet" in data[:1024].lower()
    tris: list[tuple] = []

    if is_ascii:
        verts = []
        for line in data.decode("latin-1").splitlines():
            s = line.strip()
            if s.startswith("vertex"):
                _, x, y, z = s.split()[:4]
                verts.append((float(x), float(y), float(z)))
        for i in range(0, len(verts) - 2, 3):
            tris.append((verts[i], verts[i + 1], verts[i + 2]))
    else:
        n = struct.unpack("<I", data[80:84])[0]
        off = 84
        for _ in range(n):
            v = struct.unpack("<12fH", data[off : off + 50])
            off += 50
            tris.append(((v[3], v[4], v[5]), (v[6], v[7], v[8]), (v[9], v[10], v[11])))
    return tris


def triangles_to_shape(tris) -> cq.Shape:
    """Build a displayable cq.Shape (compound of planar faces) from triangles."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.gp import gp_Pnt
    from OCP.TopoDS import TopoDS_Compound

    builder = BRep_Builder()
    comp = TopoDS_Compound()
    builder.MakeCompound(comp)

    for a, b, c in tris:
        poly = BRepBuilderAPI_MakePolygon(gp_Pnt(*a), gp_Pnt(*b), gp_Pnt(*c), True)
        if not poly.IsDone():
            continue  # skip degenerate triangle
        face = BRepBuilderAPI_MakeFace(poly.Wire(), True)
        if not face.IsDone():
            continue
        builder.Add(comp, face.Face())

    return cq.Shape(comp)


def load_reference(path: str | Path, center: bool | str = False) -> cq.Shape:
    """Read an STL or STEP into a displayable cq.Shape.

    STL -> compound of triangle faces (mesh-only). STEP -> exact B-rep, so
    faces/edges/holes can be measured precisely in the viewer.

    `center` re-positions the shape so you can overlay it on origin-modeled geometry:
        False   -> leave in its original coordinate frame
        "xy"    -> center the footprint on X/Y, keep Z (part still rests on z=0)
        True    -> center the bounding box on the origin in all three axes
    """
    if str(path).lower().endswith((".step", ".stp")):
        shape = cq.importers.importStep(str(path)).val()
    else:
        shape = triangles_to_shape(_read_triangles(path))
    if center:
        bb = shape.BoundingBox()
        dx = -(bb.xmin + bb.xmax) / 2
        dy = -(bb.ymin + bb.ymax) / 2
        dz = 0.0 if center == "xy" else -(bb.zmin + bb.zmax) / 2
        shape = shape.translate(cq.Vector(dx, dy, dz))
    return shape


def load_solid(path: str | Path, center: bool | str = False) -> cq.Shape:
    """Load a file as a *solid* usable in booleans (not just for display).

    STEP imports directly. STL is sewn: triangle faces -> shell -> solid.
    Same `center` semantics as load_reference, so frames line up.
    """
    if str(path).lower().endswith((".step", ".stp")):
        return load_reference(path, center=center)

    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    from OCP.ShapeFix import ShapeFix_Solid
    from OCP.TopAbs import TopAbs_ShapeEnum
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS, TopoDS_Solid

    # Sewing a large mesh is slow (~25s for 12k tris) — cache the sewn solid
    # as a .brep next to the source and reload that on subsequent runs.
    cache = Path(str(path) + f".{center}.brep"
                 if center else str(path) + ".brep")
    if cache.exists() and cache.stat().st_mtime > Path(path).stat().st_mtime:
        import cadquery as _cq

        return _cq.Shape.importBrep(str(cache))

    mesh = load_reference(path, center=center)  # compound of triangle faces
    sew = BRepBuilderAPI_Sewing(1e-6)
    for f in mesh.Faces():
        sew.Add(f.wrapped)
    sew.Perform()
    sewed = sew.SewedShape()

    exp = TopExp_Explorer(sewed, TopAbs_ShapeEnum.TopAbs_SHELL)
    if not exp.More():
        raise ValueError(f"could not sew {path} into a closed shell")
    shell = TopoDS.Shell_s(exp.Current())

    solid = TopoDS_Solid()
    builder = BRep_Builder()
    builder.MakeSolid(solid)
    builder.Add(solid, shell)
    fixer = ShapeFix_Solid(solid)
    fixer.Perform()
    shape = cq.Shape(fixer.Solid())
    if shape.Volume() < 0:  # inverted orientation
        shape = cq.Shape(shape.wrapped.Complemented())
    shape.exportBrep(str(cache))
    return shape


def bbox(path: str | Path) -> dict:
    """Bounding box of an STL, as {x:(min,max,len), y:..., z:...}."""
    bb = load_reference(path).BoundingBox()
    return {
        "x": (bb.xmin, bb.xmax, bb.xlen),
        "y": (bb.ymin, bb.ymax, bb.ylen),
        "z": (bb.zmin, bb.zmax, bb.zlen),
    }


def vertices(path: str | Path) -> list[tuple[float, float, float]]:
    """Raw deduplicated vertices of an STL — handy for ad-hoc measuring."""
    pts = {p for tri in _read_triangles(path) for p in tri}
    return sorted(pts)
