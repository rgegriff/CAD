"""cadlib/test_focus.py"""
import pytest

from cadlib import focus


def test_read_missing_is_none(tmp_path):
    assert focus.read(path=tmp_path / "focus") is None


def test_write_validates_against_registry(tmp_path):
    p = tmp_path / "focus"
    focus.write("ikea_lack.cornerpart_w_hinge", path=p)
    assert focus.read(path=p) == "ikea_lack.cornerpart_w_hinge"
    with pytest.raises(ValueError):
        focus.write("no_such_part", path=p)


def test_clear(tmp_path):
    p = tmp_path / "focus"
    focus.write("rolling_ring_cvt", path=p)
    focus.clear(path=p)
    assert focus.read(path=p) is None
    focus.clear(path=p)                          # idempotent


def test_cli_steps_uses_focus(tmp_path, monkeypatch, capsys):
    from cadlib import cli
    monkeypatch.setattr(focus, "FOCUS_FILE", tmp_path / "focus")
    focus.write("ikea_lack.cornerpart_w_hinge", path=tmp_path / "focus")
    rc = cli.main(["steps", "--depth", "0"])
    out = capsys.readouterr().out
    assert rc == 0 and "build" in out
