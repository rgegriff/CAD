# cadlib/test_watcher.py
"""Tests for change detection and the rebuild loop."""

import asyncio
import time

from cadlib import watcher


def test_part_dirs_follows_imports(tmp_path, monkeypatch):
    # Self-contained fixture (not a repo part) so this passes on a clean
    # checkout regardless of which real parts do/don't cross-import.
    monkeypatch.setattr(watcher, "PARTS_ROOT", tmp_path)
    (tmp_path / "part_a").mkdir()
    (tmp_path / "part_a" / "__init__.py").write_text("from parts.part_b import build\n")
    (tmp_path / "part_b").mkdir()
    (tmp_path / "part_b" / "__init__.py").write_text("")

    dirs = watcher.part_dirs("part_a")

    assert dirs == {tmp_path / "part_a", tmp_path / "part_b"}


def test_stale_parts_flags_missing_glb(tmp_path):
    assert "mk3s_motor_plate" in watcher.stale_parts(tmp_path)


def test_stale_parts_clears_after_touch(tmp_path):
    glb = tmp_path / "mk3s_motor_plate.glb"
    glb.write_bytes(b"glTF fake")
    future = time.time() + 3600
    import os; os.utime(glb, (future, future))
    assert "mk3s_motor_plate" not in watcher.stale_parts(tmp_path)


def test_rebuild_success_and_error(tmp_path):
    ok = watcher.rebuild("mk3s_motor_plate", tmp_path)
    assert ok == {"event": "updated", "part": "mk3s_motor_plate"}
    assert (tmp_path / "mk3s_motor_plate.glb").read_bytes()[:4] == b"glTF"

    bad = watcher.rebuild("no_such_part", tmp_path)
    assert bad["event"] == "error"
    assert "no_such_part" in bad["traceback"]
