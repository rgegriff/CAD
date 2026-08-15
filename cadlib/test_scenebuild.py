"""Tests for cadlib.scenebuild — the scene-build subprocess runner. Mirrors
cadlib.glb's crash-isolation contract (exit 1 + traceback on stderr, never a
half-written output) but for a whole manifest + one GLB per scene element."""

from __future__ import annotations

import io
import json
import subprocess
import sys

import numpy as np
import pytest
import trimesh

from cadlib import scenebuild
from cadlib.scene import DEFAULT_OVERAGE_T, GREY, SceneElement


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "cadlib.scenebuild", *args],
        capture_output=True, text=True,
    )


def _load_manifest(outdir):
    return json.loads((outdir / "manifest.json").read_text())


# --- full mode, real part --------------------------------------------------

def test_full_mode_runner_real_part(tmp_path):
    outdir = tmp_path / "scene"
    proc = _run("mk3s_motor_plate", "full", str(outdir))
    assert proc.returncode == 0, proc.stderr

    manifest = _load_manifest(outdir)
    assert manifest["part"] == "mk3s_motor_plate"
    assert manifest["mode"] == "full"
    assert manifest["t"] is None
    assert len(manifest["elements"]) >= 2  # part + at least the STL ref

    part_el = manifest["elements"][0]
    assert part_el["key"] == "part"
    assert part_el["name"] == "part"
    assert part_el["url"] == "/parts/mk3s_motor_plate/scene/part.glb?mode=full"
    assert part_el["color"] == list(GREY)
    assert part_el["alpha"] == 1.0
    assert part_el["enabled"] is True

    for el in manifest["elements"]:
        glb_path = outdir / f"{el['key']}.glb"
        assert glb_path.exists(), el
        assert glb_path.read_bytes()[:4] == b"glTF"


def test_full_mode_glb_material_matches_manifest_color_and_alpha(tmp_path):
    """The GLB burned-before-by-dropped-visuals check: reload each element
    GLB with trimesh and confirm the baked material matches the manifest."""
    outdir = tmp_path / "scene"
    proc = _run("mk3s_motor_plate", "full", str(outdir))
    assert proc.returncode == 0, proc.stderr
    manifest = _load_manifest(outdir)

    for el in manifest["elements"]:
        data = (outdir / f"{el['key']}.glb").read_bytes()
        scene = trimesh.load(io.BytesIO(data), file_type="glb")
        mesh = next(iter(scene.geometry.values()))
        mat = mesh.visual.material
        rgba = mat.baseColorFactor
        assert abs(rgba[0] / 255 - el["color"][0]) < 0.01
        assert abs(rgba[1] / 255 - el["color"][1]) < 0.01
        assert abs(rgba[2] / 255 - el["color"][2]) < 0.01
        assert abs(rgba[3] / 255 - el["alpha"]) < 0.01
        if el["alpha"] < 1.0:
            assert mat.alphaMode == "BLEND"
        else:
            assert mat.alphaMode in (None, "OPAQUE")


# --- overage mode, real part w/ ref -----------------------------------------

def test_overage_mode_runner_real_part_explicit_t(tmp_path):
    outdir = tmp_path / "scene"
    proc = _run("mk3s_motor_plate", "overage", "--t", "0.5", str(outdir))
    assert proc.returncode == 0, proc.stderr

    manifest = _load_manifest(outdir)
    assert manifest["mode"] == "overage"
    assert manifest["t"] == 0.5
    assert len(manifest["elements"]) == 4

    for el in manifest["elements"]:
        assert (outdir / f"{el['key']}.glb").exists()
        assert el["url"] == (
            f"/parts/mk3s_motor_plate/scene/{el['key']}.glb?mode=overage&t=0.5"
        )


def test_overage_mode_runner_default_t_when_omitted(tmp_path):
    outdir = tmp_path / "scene"
    proc = _run("mk3s_motor_plate", "overage", str(outdir))
    assert proc.returncode == 0, proc.stderr

    manifest = _load_manifest(outdir)
    assert manifest["t"] == DEFAULT_OVERAGE_T
    for el in manifest["elements"]:
        assert f"&t={DEFAULT_OVERAGE_T:g}" in el["url"]


# --- errors ------------------------------------------------------------

def test_overage_no_ref_exits_1_with_error_text(tmp_path):
    outdir = tmp_path / "scene"
    proc = _run("threshold_v2", "overage", str(outdir))
    assert proc.returncode == 1
    assert "no STL reference for overage" in proc.stderr
    assert not outdir.exists()


def test_bad_part_exits_1_with_traceback(tmp_path):
    outdir = tmp_path / "scene"
    proc = _run("no_such_part", "full", str(outdir))
    assert proc.returncode == 1
    assert "no_such_part" in proc.stderr
    assert not outdir.exists()


def test_usage_error_exits_2():
    proc = _run("only_one_arg")
    assert proc.returncode == 2


# --- atomicity -----------------------------------------------------------

def test_atomicity_no_outdir_left_behind_on_element_failure(tmp_path, monkeypatch):
    """Simulate a crash partway through per-element GLB export: outdir must
    never appear, and the `.tmp` staging dir must be cleaned up too."""
    elements = [
        SceneElement(key="a", name="a", verts=np.zeros((3, 3)),
                     faces=np.array([[0, 1, 2]]), color=(1.0, 0.0, 0.0), alpha=1.0),
        SceneElement(key="b", name="b", verts=np.zeros((3, 3)),
                     faces=np.array([[0, 1, 2]]), color=(0.0, 1.0, 0.0), alpha=1.0),
    ]
    monkeypatch.setattr(scenebuild, "build_scene", lambda *a, **k: elements)

    calls = {"n": 0}

    def flaky(verts, faces, color, alpha):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("boom")
        return b"glTF-fake-bytes"

    monkeypatch.setattr(scenebuild, "mesh_to_glb_bytes", flaky)

    outdir = tmp_path / "scene"
    with pytest.raises(RuntimeError, match="boom"):
        scenebuild.build_scene_dir("whatever", "full", outdir)

    assert not outdir.exists()
    assert not any(tmp_path.glob("*.tmp"))
