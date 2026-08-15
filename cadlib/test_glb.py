"""Tests for GLB export."""

import io
import subprocess
import sys

import cadquery as cq
import numpy as np
import trimesh

from cadlib import glb


def test_to_glb_bytes_box():
    data = glb.to_glb_bytes(cq.Workplane().box(2, 2, 2))
    assert data[:4] == b"glTF"
    scene = trimesh.load(io.BytesIO(data), file_type="glb")
    mesh = next(iter(scene.geometry.values()))
    assert len(mesh.faces) == 12  # a box tessellates to 12 triangles


def test_to_glb_bytes_asymmetric_box_rotated():
    """Verify Z-up→Y-up rotation is applied: box(2,4,6) should have extents (2,6,4)."""
    data = glb.to_glb_bytes(cq.Workplane().box(2, 4, 6))
    assert data[:4] == b"glTF"
    scene = trimesh.load(io.BytesIO(data), file_type="glb")
    mesh = next(iter(scene.geometry.values()))
    # After -90° rotation about X: (X, Y, Z) → (X, Z, -Y)
    # Original: (2, 4, 6) → Rotated: (2, 6, 4)
    extents = mesh.extents
    assert abs(extents[0] - 2.0) < 0.01  # X unchanged
    assert abs(extents[1] - 6.0) < 0.01  # Y becomes original Z
    assert abs(extents[2] - 4.0) < 0.01  # Z becomes original Y


def test_to_glb_bytes_carries_color():
    """Verify DEFAULT_COLOR reaches the exported GLB."""
    data = glb.to_glb_bytes(cq.Workplane().box(2, 2, 2))
    scene = trimesh.load(io.BytesIO(data), file_type="glb")
    mesh = next(iter(scene.geometry.values()))
    # Verify the mesh has vertex colors
    assert mesh.visual.vertex_colors is not None
    colors = mesh.visual.vertex_colors
    assert len(colors) > 0
    # First vertex should have the DEFAULT_COLOR scaled to 0-255
    expected_rgba = [int(c * 255) for c in glb.DEFAULT_COLOR.toTuple()]
    assert tuple(colors[0]) == tuple(expected_rgba)


def test_runner_builds_real_part(tmp_path):
    out = tmp_path / "mk3s_motor_plate.glb"
    proc = subprocess.run(
        [sys.executable, "-m", "cadlib.glb", "mk3s_motor_plate", str(out)],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert out.read_bytes()[:4] == b"glTF"


def test_runner_bad_part_fails_with_traceback(tmp_path):
    proc = subprocess.run(
        [sys.executable, "-m", "cadlib.glb", "no_such_part", str(tmp_path / "x.glb")],
        capture_output=True, text=True,
    )
    assert proc.returncode == 1
    assert "no_such_part" in proc.stderr


# --- mesh_to_glb_bytes (per-element scene export, shared by scenebuild) ----

def _tetra():
    verts = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=float)
    faces = np.array([[0, 1, 2], [0, 1, 3], [0, 2, 3], [1, 2, 3]])
    return verts, faces


def test_mesh_to_glb_bytes_material_color_and_alpha_survive_reload():
    """Burned before by silently-dropped visuals: verify by reloading the
    GLB with trimesh and asserting the material carries color+alpha."""
    verts, faces = _tetra()
    color = (0.88, 0.75, 0.25)
    alpha = 0.35
    data = glb.mesh_to_glb_bytes(verts, faces, color, alpha)
    assert data[:4] == b"glTF"

    scene = trimesh.load(io.BytesIO(data), file_type="glb")
    mesh = next(iter(scene.geometry.values()))
    mat = mesh.visual.material
    rgba = mat.baseColorFactor
    assert abs(rgba[0] / 255 - color[0]) < 0.01
    assert abs(rgba[1] / 255 - color[1]) < 0.01
    assert abs(rgba[2] / 255 - color[2]) < 0.01
    assert abs(rgba[3] / 255 - alpha) < 0.01
    assert mat.alphaMode == "BLEND"


def test_mesh_to_glb_bytes_opaque_alpha_is_not_blend():
    verts, faces = _tetra()
    data = glb.mesh_to_glb_bytes(verts, faces, (0.78, 0.78, 0.80), 1.0)
    scene = trimesh.load(io.BytesIO(data), file_type="glb")
    mesh = next(iter(scene.geometry.values()))
    assert mesh.visual.material.alphaMode in (None, "OPAQUE")


def test_mesh_to_glb_bytes_applies_yup_rotation():
    shape = cq.Workplane().box(2, 4, 6).val()
    verts_list, tris = shape.tessellate(0.01)
    verts = np.array([(v.x, v.y, v.z) for v in verts_list])
    faces = np.array(tris, dtype=np.int64)

    data = glb.mesh_to_glb_bytes(verts, faces, (0.5, 0.5, 0.5), 1.0)
    scene = trimesh.load(io.BytesIO(data), file_type="glb")
    mesh = next(iter(scene.geometry.values()))
    extents = mesh.extents
    assert abs(extents[0] - 2.0) < 0.01
    assert abs(extents[1] - 6.0) < 0.01
    assert abs(extents[2] - 4.0) < 0.01
