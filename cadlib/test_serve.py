"""Tests for the serve app (REST + WS broadcast)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cadlib import serve


@pytest.fixture
def client(tmp_path):
    return TestClient(serve.create_app(cache_dir=tmp_path))


# --- cadquery-free import ---------------------------------------------------
#
# cadlib.scene imports cadquery/OCC at module scope. serve.py is the
# long-running server process — it must never import cadlib.scene (or
# anything else that drags cadquery in) at module load, or on first scene
# request: that stalls the event loop and pins the memory for the process's
# life. serve.DEFAULT_OVERAGE_T is a separate literal for exactly this
# reason; this test just proves it hasn't drifted from the source of truth.


def test_serve_default_overage_t_matches_scene():
    from cadlib import scene  # local: importing cadquery here (test process) is fine

    assert serve.DEFAULT_OVERAGE_T == scene.DEFAULT_OVERAGE_T


def test_importing_serve_does_not_pull_in_cadquery():
    # Subprocess, not monkeypatching sys.modules in-process: this test file's
    # OWN import of `cadlib.serve` above already shares this test process
    # with whatever else pytest imported, so only a fresh interpreter proves
    # cadlib.serve itself is clean.
    proc = subprocess.run(
        [sys.executable, "-c",
         "import cadlib.serve, sys; sys.exit(1 if 'cadquery' in sys.modules else 0)"],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, (
        f"cadlib.serve import pulled in cadquery\nstdout={proc.stdout}\nstderr={proc.stderr}")


def test_parts_lists_registry(client):
    names = [p["name"] for p in client.get("/parts").json()]
    assert "mk3s_motor_plate" in names


def test_glb_404_before_built(client):
    assert client.get("/parts/mk3s_motor_plate.glb").status_code == 404


def test_glb_served_after_built(tmp_path):
    client = TestClient(serve.create_app(cache_dir=tmp_path))
    (tmp_path / "mk3s_motor_plate.glb").write_bytes(b"glTF fake")
    r = client.get("/parts/mk3s_motor_plate.glb")
    assert r.status_code == 200
    assert r.content == b"glTF fake"


@pytest.mark.asyncio
async def test_broadcast_drops_dead_clients(tmp_path):
    app = serve.create_app(cache_dir=tmp_path)

    class Live:
        def __init__(self): self.sent = []
        async def send_json(self, msg): self.sent.append(msg)

    class Dead:
        async def send_json(self, msg): raise RuntimeError("gone")

    live, dead = Live(), Dead()
    app.state.clients = {live, dead}
    await serve.broadcast(app, {"event": "updated", "part": "x"})
    assert live.sent == [{"event": "updated", "part": "x"}]
    assert app.state.clients == {live}


# --- scene manifest route -------------------------------------------------
#
# subprocess.run is monkeypatched in every test below (`serve.subprocess.run`)
# rather than actually spawning cadlib.scenebuild — cadlib.scenebuild's own
# subprocess contract is covered by cadlib/test_scenebuild.py; here we only
# need to prove serve.py's cache/lock/error-mapping logic. The fake mimics
# scenebuild's argv layout: [python, -m, cadlib.scenebuild, part, mode, outdir, (--t, T)].


def _outdir_from_cmd(cmd: list[str]) -> Path:
    assert cmd[1:3] == ["-m", "cadlib.scenebuild"]
    return Path(cmd[5])


def _fake_build_ok(manifest: dict, glb_names: list[str] = ("part",)):
    def fake_run(cmd, capture_output=True, text=True):
        outdir = _outdir_from_cmd(cmd)
        outdir.mkdir(parents=True, exist_ok=True)
        (outdir / "manifest.json").write_text(json.dumps(manifest))
        for key in glb_names:
            (outdir / f"{key}.glb").write_bytes(b"glTF-fake")
        return subprocess.CompletedProcess(cmd, 0, "", "")
    return fake_run


def _fail_if_called(*a, **k):
    raise AssertionError("subprocess.run must not be called here")


def test_scene_manifest_cache_miss_builds_then_serves(tmp_path, monkeypatch):
    manifest = {
        "part": "mk3s_motor_plate", "mode": "full", "t": None,
        "elements": [{"key": "part", "name": "part",
                      "url": "/parts/mk3s_motor_plate/scene/part.glb?mode=full",
                      "color": [0.78, 0.78, 0.8], "alpha": 1.0, "enabled": True}],
    }
    calls = []

    def fake_run(cmd, capture_output=True, text=True):
        calls.append(cmd)
        return _fake_build_ok(manifest)(cmd, capture_output, text)

    monkeypatch.setattr(serve.subprocess, "run", fake_run)
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/mk3s_motor_plate/scene", params={"mode": "full"})

    assert r.status_code == 200
    assert r.json() == manifest
    assert len(calls) == 1


def test_scene_manifest_cache_hit_skips_rebuild(tmp_path, monkeypatch):
    scene_dir = tmp_path / "scenes" / "mk3s_motor_plate" / "full"
    scene_dir.mkdir(parents=True)
    manifest = {"part": "mk3s_motor_plate", "mode": "full", "t": None, "elements": []}
    (scene_dir / "manifest.json").write_text(json.dumps(manifest))

    monkeypatch.setattr(serve.subprocess, "run", _fail_if_called)
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/mk3s_motor_plate/scene", params={"mode": "full"})

    assert r.status_code == 200
    assert r.json() == manifest


def test_scene_manifest_t_numeric_normalization_hits_same_cache(tmp_path, monkeypatch):
    """t=0.3 and t=0.30 must resolve to the same cache dir (parsed to float,
    formatted with :g — same rule scenebuild uses for element URLs)."""
    scene_dir = tmp_path / "scenes" / "mk3s_motor_plate" / "overage-t0.3"
    scene_dir.mkdir(parents=True)
    manifest = {"part": "mk3s_motor_plate", "mode": "overage", "t": 0.3, "elements": []}
    (scene_dir / "manifest.json").write_text(json.dumps(manifest))

    monkeypatch.setattr(serve.subprocess, "run", _fail_if_called)
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/mk3s_motor_plate/scene", params={"mode": "overage", "t": "0.30"})

    assert r.status_code == 200
    assert r.json() == manifest


def test_scene_manifest_full_mode_ignores_t(tmp_path, monkeypatch):
    scene_dir = tmp_path / "scenes" / "mk3s_motor_plate" / "full"
    scene_dir.mkdir(parents=True)
    manifest = {"part": "mk3s_motor_plate", "mode": "full", "t": None, "elements": []}
    (scene_dir / "manifest.json").write_text(json.dumps(manifest))

    monkeypatch.setattr(serve.subprocess, "run", _fail_if_called)
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/mk3s_motor_plate/scene", params={"mode": "full", "t": "99"})

    assert r.status_code == 200


def test_scene_manifest_unknown_mode_422_no_subprocess(tmp_path, monkeypatch):
    monkeypatch.setattr(serve.subprocess, "run", _fail_if_called)
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/mk3s_motor_plate/scene", params={"mode": "bogus"})

    assert r.status_code == 422


def test_scene_manifest_unknown_part_404(tmp_path, monkeypatch):
    monkeypatch.setattr(serve.subprocess, "run", _fail_if_called)
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/no_such_part/scene", params={"mode": "full"})

    assert r.status_code == 404


def test_scene_manifest_no_ref_overage_422(tmp_path, monkeypatch):
    def fake_run(cmd, capture_output=True, text=True):
        return subprocess.CompletedProcess(
            cmd, 1, "", "cadlib.scene.SceneError: no STL reference for overage\n")

    monkeypatch.setattr(serve.subprocess, "run", fake_run)
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/mk3s_motor_plate/scene", params={"mode": "overage"})

    assert r.status_code == 422
    assert r.json() == {"error": "no STL reference for overage"}


def test_scene_manifest_build_crash_500_relays_traceback(tmp_path, monkeypatch):
    def fake_run(cmd, capture_output=True, text=True):
        return subprocess.CompletedProcess(
            cmd, 1, "", "Traceback (most recent call last):\nRuntimeError: boom\n")

    monkeypatch.setattr(serve.subprocess, "run", fake_run)
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/mk3s_motor_plate/scene", params={"mode": "full"})

    assert r.status_code == 500
    body = r.json()
    assert "error" in body
    assert "boom" in body["traceback"]


def test_scene_manifest_stale_dir_and_tmp_cleared_before_rebuild(tmp_path, monkeypatch):
    """Forward-flag from Task 2 review: a leftover non-manifest scene dir
    (or stale .tmp) must be cleared before the subprocess runs, since
    os.replace() onto a non-empty dir errors on Linux."""
    scene_dir = tmp_path / "scenes" / "mk3s_motor_plate" / "full"
    scene_dir.mkdir(parents=True)
    (scene_dir / "garbage.txt").write_text("stale junk, no manifest.json")
    tmp_dir = scene_dir.with_name(scene_dir.name + ".tmp")
    tmp_dir.mkdir(parents=True)
    (tmp_dir / "leftover.glb").write_bytes(b"stale")

    manifest = {"part": "mk3s_motor_plate", "mode": "full", "t": None, "elements": []}

    def fake_run(cmd, capture_output=True, text=True):
        outdir = _outdir_from_cmd(cmd)
        assert not outdir.exists(), "outdir must be cleared before scenebuild runs"
        assert not outdir.with_name(outdir.name + ".tmp").exists()
        return _fake_build_ok(manifest)(cmd, capture_output, text)

    monkeypatch.setattr(serve.subprocess, "run", fake_run)
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/mk3s_motor_plate/scene", params={"mode": "full"})

    assert r.status_code == 200
    assert r.json() == manifest


def test_scene_manifest_stale_scene_generation_triggers_rebuild(tmp_path, monkeypatch):
    """Task-2 stale-scene window: a save landing mid-build bumps
    app.state.scene_gen (cadlib/cli.py's `notify` does this on every watcher
    "updated" event — see test_cli.py/manual review, not unit-tested here
    since it's a one-liner in the closure). The manifest route must detect
    the mismatch after its build completes and rebuild once against the new
    source, rather than os.replace()-ing in a manifest built from stale
    source. Simulated here by bumping scene_gen from inside the fake
    subprocess.run on its first call, mimicking a save landing mid-build."""
    app = serve.create_app(cache_dir=tmp_path)
    stale_manifest = {
        "part": "mk3s_motor_plate", "mode": "full", "t": None,
        "elements": [{"key": "part", "name": "part", "url": "stale",
                      "color": [0, 0, 0], "alpha": 1.0, "enabled": True}],
    }
    fresh_manifest = {
        "part": "mk3s_motor_plate", "mode": "full", "t": None,
        "elements": [{"key": "part", "name": "part", "url": "fresh",
                      "color": [0, 0, 0], "alpha": 1.0, "enabled": True}],
    }
    calls = []

    def fake_run(cmd, capture_output=True, text=True):
        calls.append(cmd)
        if len(calls) == 1:
            # A save "lands" mid-build — bump the generation the way
            # cli.py's notify does on a watcher "updated" event, before this
            # build's (now-stale) manifest gets written.
            app.state.scene_gen["mk3s_motor_plate"] = 1
            return _fake_build_ok(stale_manifest)(cmd, capture_output, text)
        return _fake_build_ok(fresh_manifest)(cmd, capture_output, text)

    monkeypatch.setattr(serve.subprocess, "run", fake_run)
    client = TestClient(app)

    r = client.get("/parts/mk3s_motor_plate/scene", params={"mode": "full"})

    assert r.status_code == 200
    assert len(calls) == 2, "generation mismatch must trigger exactly one rebuild"
    assert r.json() == fresh_manifest


def test_scene_manifest_generation_unchanged_builds_once(tmp_path, monkeypatch):
    """The common case (no save races the build): no second subprocess call."""
    manifest = {"part": "mk3s_motor_plate", "mode": "full", "t": None, "elements": []}
    calls = []

    def fake_run(cmd, capture_output=True, text=True):
        calls.append(cmd)
        return _fake_build_ok(manifest)(cmd, capture_output, text)

    monkeypatch.setattr(serve.subprocess, "run", fake_run)
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/mk3s_motor_plate/scene", params={"mode": "full"})

    assert r.status_code == 200
    assert len(calls) == 1
    assert r.json() == manifest


# --- scene element route --------------------------------------------------


def test_scene_element_served_from_cache(tmp_path):
    scene_dir = tmp_path / "scenes" / "mk3s_motor_plate" / "full"
    scene_dir.mkdir(parents=True)
    (scene_dir / "part.glb").write_bytes(b"glTF-fake")
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/mk3s_motor_plate/scene/part.glb", params={"mode": "full"})

    assert r.status_code == 200
    assert r.content == b"glTF-fake"


def test_scene_element_404_when_not_cached(tmp_path):
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/mk3s_motor_plate/scene/part.glb", params={"mode": "full"})

    assert r.status_code == 404


def test_scene_element_overage_t_dir_lookup(tmp_path):
    scene_dir = tmp_path / "scenes" / "mk3s_motor_plate" / "overage-t0.5"
    scene_dir.mkdir(parents=True)
    (scene_dir / "over_part.glb").write_bytes(b"glTF-fake")
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/mk3s_motor_plate/scene/over_part.glb",
                    params={"mode": "overage", "t": "0.50"})

    assert r.status_code == 200
    assert r.content == b"glTF-fake"


def test_scene_element_unknown_mode_422(tmp_path):
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/mk3s_motor_plate/scene/part.glb", params={"mode": "bogus"})

    assert r.status_code == 422


def test_scene_element_unknown_part_404(tmp_path):
    client = TestClient(serve.create_app(cache_dir=tmp_path))

    r = client.get("/parts/no_such_part/scene/part.glb", params={"mode": "full"})

    assert r.status_code == 404
