"""Tests for GLB export."""

import io
import subprocess
import sys

import cadquery as cq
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
