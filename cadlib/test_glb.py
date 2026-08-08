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


def test_runner_builds_real_part(tmp_path):
    out = tmp_path / "led_grid_bezel.glb"
    proc = subprocess.run(
        [sys.executable, "-m", "cadlib.glb", "led_grid_bezel", str(out)],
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
