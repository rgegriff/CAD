"""Scene build subprocess runner — the scene analogue of cadlib.glb: runs
headless (no polyscope), composes a named part's scene via
cadlib.scene.build_scene, and writes a manifest.json + one GLB per element
into an output directory.

Crash-isolated like cadlib.glb: any failure exits 1 with a traceback on
stderr, and `<outdir>` is never left partially written — the build happens
in `<outdir>.tmp`, then the whole directory is atomically renamed into
place with os.replace().

Runnable as:
    python -m cadlib.scenebuild <part> <mode> [--t T] <outdir>
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import traceback
from pathlib import Path

from cadlib.glb import mesh_to_glb_bytes
from cadlib.scene import DEFAULT_OVERAGE_T, build_scene


def _element_url(part: str, mode: str, key: str, effective_t: float | None) -> str:
    """Server-relative element URL — Task 3's serve routes match this
    exactly. `&t=` is only appended for overage (per spec)."""
    url = f"/parts/{part}/scene/{key}.glb?mode={mode}"
    if mode == "overage":
        url += f"&t={effective_t:g}"
    return url


def build_scene_dir(part: str, mode: str, outdir: Path, t: float | None = None) -> None:
    """Compose `part`'s `mode` scene and write manifest.json + <key>.glb per
    element atomically into `outdir`. Raises on any failure (SceneError,
    missing part, per-element export errors, ...) — the CLI below turns
    that into exit 1 + traceback; on-disk state is never a partial
    `outdir`, since everything is staged in `<outdir>.tmp` first and only
    `os.replace()`d into place once the whole build has succeeded."""
    elements = build_scene(part, mode, t=t)  # SceneError propagates as-is

    effective_t = None
    if mode == "overage":
        effective_t = DEFAULT_OVERAGE_T if t is None else t

    tmp = outdir.with_name(outdir.name + ".tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    try:
        manifest_elements = []
        for el in elements:
            data = mesh_to_glb_bytes(el.verts, el.faces, el.color, el.alpha)
            (tmp / f"{el.key}.glb").write_bytes(data)
            manifest_elements.append({
                "key": el.key,
                "name": el.name,
                "url": _element_url(part, mode, el.key, effective_t),
                "color": list(el.color),
                "alpha": el.alpha,
                "enabled": el.enabled,
            })

        manifest = {
            "part": part,
            "mode": mode,
            "t": effective_t,
            "elements": manifest_elements,
        }
        (tmp / "manifest.json").write_text(json.dumps(manifest, indent=2))
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise

    os.replace(tmp, outdir)  # atomic: readers never see a half-written scene


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m cadlib.scenebuild")
    ap.add_argument("part")
    ap.add_argument("mode")
    ap.add_argument("outdir")
    ap.add_argument("--t", type=float, default=None)
    args = ap.parse_args(argv)  # exits 2 on usage error

    try:
        build_scene_dir(args.part, args.mode, Path(args.outdir), t=args.t)
    except Exception:
        traceback.print_exc()
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
