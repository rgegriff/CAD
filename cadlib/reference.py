"""Load STLs as *reference* geometry for the remodel workflow.

We are not doing mesh booleans — STLs are imported only to look at and measure
against while you model exact B-rep solids on top. An STL is read into an OCCT
triangulated face (no surface, just the mesh) which the OCP viewer can display
and CadQuery can give us a bounding box for.
"""

from __future__ import annotations

from pathlib import Path

import cadquery as cq


def load_reference(path: str | Path) -> cq.Shape:
    """Read an STL file into a displayable (mesh-only) cq.Shape."""
    path = str(path)
    from OCP.BRep import BRep_Builder
    from OCP.RWStl import RWStl
    from OCP.TopoDS import TopoDS_Face

    # RWStl.ReadFile is exposed as a static method (the `_s` suffix in OCP).
    reader = getattr(RWStl, "ReadFile_s", None) or RWStl.ReadFile
    triangulation = reader(path)

    face = TopoDS_Face()
    BRep_Builder().MakeFace(face, triangulation)
    return cq.Shape(face)


def bbox(path: str | Path) -> dict:
    """Bounding box of an STL, as {x:(min,max,len), y:..., z:...}."""
    bb = load_reference(path).BoundingBox()
    return {
        "x": (bb.xmin, bb.xmax, bb.xlen),
        "y": (bb.ymin, bb.ymax, bb.ylen),
        "z": (bb.zmin, bb.zmax, bb.zlen),
    }


def vertices(path: str | Path) -> list[tuple[float, float, float]]:
    """Raw deduplicated vertices of an STL — handy for ad-hoc measuring.

    Parses the STL directly (ASCII or binary) so it needs no OCCT round-trip.
    """
    import struct

    data = Path(path).read_bytes()
    is_ascii = data[:5] == b"solid" and b"facet" in data[:1024].lower()
    pts: set[tuple[float, float, float]] = set()

    if is_ascii:
        for line in data.decode("latin-1").splitlines():
            line = line.strip()
            if line.startswith("vertex"):
                _, x, y, z = line.split()[:4]
                pts.add((float(x), float(y), float(z)))
    else:
        n = struct.unpack("<I", data[80:84])[0]
        off = 84
        for _ in range(n):
            v = struct.unpack("<12fH", data[off : off + 50])
            off += 50
            pts.add((v[3], v[4], v[5]))
            pts.add((v[6], v[7], v[8]))
            pts.add((v[9], v[10], v[11]))
    return sorted(pts)
