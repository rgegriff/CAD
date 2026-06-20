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

    for fmt in formats:
        if fmt == "dxf":
            if dxf_obj is None:
                print(f"[export] skip dxf for '{name}' (no 2D dxf() shape provided)")
                continue
            p = outdir / f"{name}.dxf"
            exporters.exportDXF(dxf_obj, str(p))
        else:
            p = outdir / f"{name}.{fmt}"
            exporters.export(obj, str(p), exportType=_EXPORT_TYPES[fmt])
        written.append(p)

    return written
