"""Export parts to GLB (glTF binary) for the phone companion app.

Runnable as `python -m cadlib.glb <part> <out.glb>` so the serve watcher can
rebuild in a subprocess — a broken part exits 1 with a traceback on stderr
instead of taking the server down.
"""

from __future__ import annotations

import sys
import tempfile
import traceback
from pathlib import Path

import cadquery as cq

DEFAULT_COLOR = cq.Color(0.85, 0.55, 0.18)  # match the viewer's amber-ish default

# STL tessellation quality: cadquery's defaults (0.1 / 0.1) facet visibly on
# phone-scale parts. Linear tolerance in mm, angular in radians.
TOLERANCE = 0.01
ANGULAR_TOLERANCE = 0.05


def _zup_to_yup(verts):
    """Rotate vertices -90° about X: CadQuery Z-up -> glTF Y-up.
    https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#coordinate-system-and-units
    Shared by to_glb_bytes (single-part export) and mesh_to_glb_bytes
    (per-element scene export) so the rotation only lives in one place."""
    import numpy as np

    cos_angle = np.cos(np.deg2rad(-90))
    sin_angle = np.sin(np.deg2rad(-90))
    rotation_matrix = np.array([
        [1, 0, 0],
        [0, cos_angle, -sin_angle],
        [0, sin_angle, cos_angle],
    ])
    return verts @ rotation_matrix.T


def to_glb_bytes(obj) -> bytes:
    """Tessellate a Workplane/Shape to GLB bytes."""
    import trimesh

    # Export to STL and load with trimesh to get a single merged mesh
    with tempfile.NamedTemporaryFile(suffix=".stl") as tf:
        asm = cq.Assembly(obj, color=DEFAULT_COLOR)
        asm.export(
            tf.name, exportType="STL",
            tolerance=TOLERANCE, angularTolerance=ANGULAR_TOLERANCE,
        )
        mesh = trimesh.load(tf.name, process=True)

    mesh.vertices = _zup_to_yup(mesh.vertices)

    # Apply color: toTuple() returns (R, G, B, A) as floats; scale to 0-255
    rgba = DEFAULT_COLOR.toTuple()
    mesh.visual.vertex_colors = [int(c * 255) for c in rgba]

    # Export to GLB
    with tempfile.NamedTemporaryFile(suffix=".glb") as f:
        mesh.export(f.name, file_type="glb")
        return Path(f.name).read_bytes()


def mesh_to_glb_bytes(verts, faces, color: tuple[float, float, float],
                       alpha: float = 1.0) -> bytes:
    """Tessellated (verts, faces) arrays -> single-mesh GLB bytes, with a
    PBR material carrying `color`/`alpha` baked in (baseColorFactor RGBA;
    alphaMode "BLEND" when alpha < 1, else the glTF-default opaque). Same
    Z-up->Y-up rotation as to_glb_bytes. Shared by cadlib.scenebuild for
    per-element scene GLBs (each scene element gets its own file+material
    rather than vertex colors, since elements can be toggled/reused
    independently)."""
    import numpy as np
    import trimesh
    from trimesh.visual.material import PBRMaterial

    rotated = _zup_to_yup(np.asarray(verts, dtype=float))
    mesh = trimesh.Trimesh(vertices=rotated, faces=np.asarray(faces), process=False)

    r, g, b = color
    material = PBRMaterial(
        baseColorFactor=[r, g, b, alpha],
        alphaMode="BLEND" if alpha < 1.0 else None,
    )
    mesh.visual = trimesh.visual.TextureVisuals(material=material)

    return mesh.export(file_type="glb")


def build_part_glb(name: str, out: Path) -> None:
    """Import a part, build() it, write GLB atomically to `out`."""
    from . import registry

    mod = registry.load_part(name)
    data = to_glb_bytes(mod.build())
    tmp = out.with_suffix(".glb.tmp")
    tmp.write_bytes(data)
    tmp.replace(out)  # atomic: readers never see a half-written GLB


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python -m cadlib.glb <part> <out.glb>", file=sys.stderr)
        return 2
    try:
        build_part_glb(argv[0], Path(argv[1]))
    except Exception:
        traceback.print_exc()
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
