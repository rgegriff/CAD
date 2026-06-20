"""`python -m parts.ender3_lid_remix` — preview the part over its references."""

from __future__ import annotations

from pathlib import Path

from cadlib import preview, reference

from . import Params, build

REFS = [
    "references/right_lid_pin27_board_hump.stl",
    "references/cableChain_link_v4.1.stl",
]


def show():
    refs = [reference.load_reference(p) for p in REFS if Path(p).exists()]
    try:
        obj = build(Params())
    except NotImplementedError:
        print("build() not implemented yet — showing reference meshes only.")
        preview.show(*refs, alphas=[0.3] * len(refs))
        return
    preview.show_with_refs(obj, refs)


if __name__ == "__main__":
    show()
