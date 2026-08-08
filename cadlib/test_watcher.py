# cadlib/test_watcher.py
"""Tests for change detection and the rebuild loop."""

import asyncio
import os
import time

from cadlib import registry, watcher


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


def test_stale_parts_flags_cadlib_changes(tmp_path, monkeypatch):
    # Self-contained fixture, following test_part_dirs_follows_imports: a
    # cadlib/ file newer than a part's GLB must flag that part stale, even
    # though the file lives outside the part's own dir tree.
    parts_root = tmp_path / "parts"
    parts_root.mkdir()
    (parts_root / "part_a").mkdir()
    (parts_root / "part_a" / "__init__.py").write_text("")
    monkeypatch.setattr(watcher, "PARTS_ROOT", parts_root)

    cadlib_root = tmp_path / "cadlib"
    cadlib_root.mkdir()
    monkeypatch.setattr(watcher, "CADLIB_ROOT", cadlib_root)
    (cadlib_root / "figures.py").write_text("# geometry helper\n")

    monkeypatch.setattr(registry, "discover_parts", lambda: {"part_a": "parts.part_a"})

    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    glb = cache_dir / "part_a.glb"
    glb.write_bytes(b"glTF fake")
    future = time.time() + 3600
    os.utime(glb, (future, future))
    os.utime(cadlib_root / "figures.py", (future - 1800, future - 1800))

    assert "part_a" not in watcher.stale_parts(cache_dir)  # sanity: nothing stale yet

    newer = time.time() + 7200
    os.utime(cadlib_root / "figures.py", (newer, newer))

    assert "part_a" in watcher.stale_parts(cache_dir)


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
