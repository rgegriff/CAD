"""Regenerate print-frame reference STLs under build/print_refs/.

`cad diff` compares a part against its REFERENCES as built. Once a part is
laid down for printing, its reference has to go through the identical
transform or the comparison is meaningless — see probing-practices.md rule 9.

These land in build/, which is gitignored, deliberately: they are derived
from Rettex31's STLs and this repo does not redistribute them. Anyone with
the donor folder can regenerate:

    python -m parts.ikea_lack.tools.make_print_refs
"""

from __future__ import annotations

import pathlib

import numpy as np
import trimesh

from cadlib.meshops import _stl_as_trimesh
from parts.ikea_lack.lack import (
    DONOR_Z, PRINT_FRAME, PRINT_REF_DIR, TWIN_SPIN_X, TWIN_SPIN_Z, donor,
    donor_twin,
)


def rotate_x(mesh: trimesh.Trimesh, deg: float) -> trimesh.Trimesh:
    m = mesh.copy()
    m.apply_transform(trimesh.transformations.rotation_matrix(
        np.radians(deg), (1, 0, 0)))
    return m


def main() -> None:
    out = pathlib.Path(PRINT_REF_DIR)
    out.mkdir(parents=True, exist_ok=True)
    jobs = []
    # PRINT_FRAME families need their own reference laid down too; TWIN_SPIN_X
    # families are already in the print pose and need only the twin re-posed.
    for family in sorted(set(PRINT_FRAME) | set(TWIN_SPIN_X)):
        spin = PRINT_FRAME.get(family, 0.0)
        if family in PRINT_FRAME:
            jobs.append((family, donor(family), spin, 0.0))
        twin = donor_twin(family)
        if twin:
            # the mirrored twin lays down with the SAME X rotation (measured:
            # -90 instead matches nothing), plus any extra spin that carries
            # the donor's choice of mirror plane into ours, then spins about
            # Z to meet the hand we actually model
            jobs.append((
                f"{family}_twin",
                twin,
                spin + TWIN_SPIN_X.get(family, 0.0),
                TWIN_SPIN_Z.get(family, 0.0),
            ))

    for family, src, spin, spin_z in jobs:
        if not src or not pathlib.Path(src).is_file():
            print(f"  skip {family}: donor STL not on this machine")
            continue
        # same pipeline the part goes through: xy-centred at the donor's own
        # z datum, then the print rotation, then re-datumed
        m = rotate_x(_stl_as_trimesh(src, center="xy"), spin)
        if spin_z:
            m.apply_transform(trimesh.transformations.rotation_matrix(
                np.radians(spin_z), (0, 0, 1)))
        lo, hi = m.bounds
        m.apply_translation((
            -(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2],
        ))
        dst = out / f"{family}.stl"
        m.export(dst)
        print(f"  wrote {dst}  bbox {(hi - lo).round(2).tolist()} -> "
              f"{(m.bounds[1] - m.bounds[0]).round(2).tolist()}")
    print(f"donor z datums used: {sorted(DONOR_Z)[:1]}... ({len(DONOR_Z)} recorded)")


if __name__ == "__main__":
    main()
