"""Discovery must find nested part families without importing anything."""

from __future__ import annotations

import textwrap

from cadlib import registry


def _pkg(root, name, init_src, **modules):
    d = root / name
    d.mkdir()
    (d / "__init__.py").write_text(textwrap.dedent(init_src))
    for mod, src in modules.items():
        (d / f"{mod}.py").write_text(textwrap.dedent(src))
    return d


BUILD = "def build():\n    return None\n"


def test_finds_top_level_and_nested(tmp_path, monkeypatch):
    parts_dir = tmp_path / "parts"
    parts_dir.mkdir()
    _pkg(parts_dir, "plain", BUILD)
    _pkg(parts_dir, "system", "FAMILIES = {}\n", widget=BUILD, lack="X = 1\n")

    import parts

    monkeypatch.setattr(parts, "__path__", [str(parts_dir)])
    found = registry.discover_parts()

    assert found["plain"] == "parts.plain"
    assert found["system.widget"] == "parts.system.widget"
    # a package whose __init__ has no build() is not itself a part
    assert "system" not in found
    # a facts module with no build() is not a part either
    assert "system.lack" not in found


def test_skips_private_and_test_modules(tmp_path, monkeypatch):
    parts_dir = tmp_path / "parts"
    parts_dir.mkdir()
    _pkg(
        parts_dir,
        "system",
        "X = 1\n",
        widget=BUILD,
        _helper=BUILD,
        test_widget=BUILD,
    )

    import parts

    monkeypatch.setattr(parts, "__path__", [str(parts_dir)])
    found = registry.discover_parts()

    assert "system.widget" in found
    assert "system._helper" not in found
    assert "system.test_widget" not in found


def test_discovery_does_not_import(tmp_path, monkeypatch):
    """A part that explodes on import must still be listed."""
    parts_dir = tmp_path / "parts"
    parts_dir.mkdir()
    _pkg(parts_dir, "broken", "raise RuntimeError('boom')\n" + BUILD)

    import parts

    monkeypatch.setattr(parts, "__path__", [str(parts_dir)])
    found = registry.discover_parts()

    assert "broken" in found


def test_real_parts_still_discovered():
    """The repo's own parts must survive the nested-discovery change."""
    found = registry.discover_parts()
    assert "ikea_lack.acrylic_glass_cornerpart" in found
    # ikea_lack itself is a part too — its build() lays out the whole system
    assert "ikea_lack" in found
    assert "ikea_lack.lack" not in found, "the facts module is not a part"
    # a known pre-existing part is untouched
    assert "mk3s_motor_plate" in found
