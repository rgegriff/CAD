"""Export a modeled part to disk in several formats."""

from __future__ import annotations

from pathlib import Path

import cadquery as cq
from cadquery import exporters

# Default 3D formats. DXF is opt-in (a part must hand us a 2D shape for it).
DEFAULT_FORMATS = ("step", "stl", "3mf")

_EXPORT_TYPES = {
    "step": exporters.ExportTypes.STEP,
    "stl": exporters.ExportTypes.STL,
    "3mf": exporters.ExportTypes.THREEMF,
}


def _welded_mesh(obj: cq.Workplane):
    """Tessellate once and weld into a single manifold trimesh.

    OCC's mesh writers emit one shell PER B-REP FACE (a part came out as
    307 fragments in the slicer). Slicers weld STL by position anyway, but
    3MF preserves the fragmentation — so both mesh formats go through this.
    """
    import tempfile

    import trimesh

    with tempfile.NamedTemporaryFile(suffix=".stl") as tf:
        exporters.export(obj, tf.name, exportType=_EXPORT_TYPES["stl"])
        m = trimesh.load(tf.name, process=True)
    m.update_faces(m.nondegenerate_faces(height=1e-7))
    m.merge_vertices()
    if not m.is_watertight:
        print("[export] WARNING: welded mesh is not watertight — "
              "check the geometry (open seams survive to the slicer)")
    return m


def export_part(
    obj: cq.Workplane,
    name: str,
    outdir: str | Path = "build",
    formats=DEFAULT_FORMATS,
    dxf_obj: cq.Workplane | None = None,
) -> list[Path]:
    """Write `obj` as `<outdir>/<name>.<fmt>` for each format. Returns paths written."""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    mesh = None

    for fmt in formats:
        if fmt == "dxf":
            if dxf_obj is None:
                print(f"[export] skip dxf for '{name}' (no 2D dxf() shape provided)")
                continue
            p = outdir / f"{name}.dxf"
            exporters.exportDXF(dxf_obj, str(p))
        elif fmt in ("stl", "3mf"):
            p = outdir / f"{name}.{fmt}"
            if mesh is None:
                mesh = _welded_mesh(obj)
            mesh.export(str(p))
        else:
            p = outdir / f"{name}.{fmt}"
            exporters.export(obj, str(p), exportType=_EXPORT_TYPES[fmt])
        written.append(p)

    return written
