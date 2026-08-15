"""Polyscope-free scene composer — the geometry/color half of polyview's
`_build_scene`, extracted so other consumers (the scene-build subprocess
runner, eventually the companion app's server routes) can compose the same
scenes without importing polyscope.

Two entry shapes:
  - the module-level composers (`_compose_full`, `_compose_overage`) take an
    already-loaded, already-built part module plus its tessellated V/F —
    polyview drives these directly since it already has the module
    hot-reloaded and built (for the diff/heatmap paths that stay there).
  - `build_scene(part_name, mode, t, tol)` is the shared, name-based
    entrypoint: it imports the part via `cadlib.registry`, builds it once,
    and wraps the composers above.

Heatmap and diff overlays are NOT here (v2) — they stay in cadlib.polyview,
which composes its base elements through this module and layers those on
top itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cadquery as cq
import numpy as np

from cadlib.meshops import _stl_as_trimesh

GOLD = (0.88, 0.75, 0.25)
GREY = (0.78, 0.78, 0.80)
MAGENTA = (1.00, 0.15, 0.85)
PALETTE = [
    (0.88, 0.31, 0.31), (0.88, 0.50, 0.19), (0.82, 0.25, 0.63),
    (0.94, 0.75, 0.19), (0.19, 0.69, 0.38), (0.19, 0.50, 0.88),
    (0.13, 0.63, 0.63), (0.50, 0.38, 0.88), (0.38, 0.75, 0.19),
]

# Overage T default when a caller doesn't pin one — matches the companion
# app's prefilled default (spec: mode row / overage dialog).
DEFAULT_OVERAGE_T = 0.3


class SceneError(Exception):
    """Bad build_scene() input: unknown mode, or overage with no STL ref."""


@dataclass
class SceneElement:
    key: str                       # filesystem-safe slug (see _slug)
    name: str                      # polyview-style display name (e.g. "ref:foo")
    verts: np.ndarray
    faces: np.ndarray
    color: tuple[float, float, float]
    alpha: float
    enabled: bool = True


def _slug(name: str) -> str:
    """Filesystem-safe key for a scene element name: ':' and '+' -> '_'."""
    return name.replace(":", "_").replace("+", "_")


def _stl_refs(mod) -> list[str]:
    """STL entries of a part module's REFERENCES (STEP refs are skipped)."""
    return [r for r in getattr(mod, "REFERENCES", []) if r.endswith(".stl")]


def _to_arrays(obj, tol: float) -> tuple[np.ndarray, np.ndarray]:
    """Tessellate a Workplane/Shape into (vertices, faces) numpy arrays."""
    shape = obj.val() if isinstance(obj, cq.Workplane) else obj
    verts, tris = shape.tessellate(tol)
    return (
        np.array([(v.x, v.y, v.z) for v in verts]),
        np.array(tris, dtype=np.int64),
    )


def _compose_full(V, F, mod, refs: list[str], tol: float,
                   components: bool) -> list[SceneElement]:
    """part + translucent gold STL refs + (optional) palette-colored,
    disabled-by-default components() — polyview's default scene plus its
    --components flag, always on."""
    elements = [SceneElement(key="part", name="part", verts=V, faces=F,
                              color=GREY, alpha=1.0)]

    for r in refs:
        tm = _stl_as_trimesh(r, center="xy")
        name = f"ref:{Path(r).stem[:32]}"
        elements.append(SceneElement(
            key=_slug(name), name=name, verts=np.asarray(tm.vertices),
            faces=np.asarray(tm.faces), color=GOLD, alpha=0.35,
        ))

    if components and hasattr(mod, "components"):
        for i, (name, v) in enumerate(mod.components().items()):
            items = v if isinstance(v, list) else [v]
            comp = cq.Compound.makeCompound(
                [x.val() if isinstance(x, cq.Workplane) else x for x in items])
            cv, cf = _to_arrays(comp, tol)
            ename = f"comp:{name}"
            elements.append(SceneElement(
                key=_slug(ename), name=ename, verts=cv, faces=cf,
                color=PALETTE[i % len(PALETTE)], alpha=0.6, enabled=False,
            ))

    return elements


def _compose_overage(V, F, mod, refs: list[str], t: float
                      ) -> list[SceneElement] | None:
    """Optical A/B pair (see cadlib.polyview module docstring): opaque
    magenta part under an opaque gold reference inflated `t` mm along its
    normals, plus the disabled-by-default inverse "under:" pair. Returns
    None (not an error) when the part has no STL reference — callers decide
    whether that's fatal (build_scene) or a silent fallback (polyview)."""
    if not refs:
        return None

    import trimesh

    ref_tm = _stl_as_trimesh(refs[0], center="xy")
    part_tm = trimesh.Trimesh(V.copy(), F.copy(), process=False)

    def puffed(tm):
        return np.asarray(tm.vertices) + t * np.asarray(tm.vertex_normals)

    over_part = "over:part"
    over_ref = f"over:ref+{t:g}"
    under_ref = "under:ref"
    under_part = f"under:part+{t:g}"
    return [
        SceneElement(key=_slug(over_part), name=over_part, verts=V, faces=F,
                     color=MAGENTA, alpha=1.0),
        SceneElement(key=_slug(over_ref), name=over_ref, verts=puffed(ref_tm),
                     faces=np.asarray(ref_tm.faces), color=GOLD, alpha=1.0),
        SceneElement(key=_slug(under_ref), name=under_ref,
                     verts=np.asarray(ref_tm.vertices),
                     faces=np.asarray(ref_tm.faces), color=MAGENTA, alpha=1.0,
                     enabled=False),
        SceneElement(key=_slug(under_part), name=under_part,
                     verts=puffed(part_tm), faces=F, color=GOLD, alpha=1.0,
                     enabled=False),
    ]


def build_scene(part_name: str, mode: str, t: float | None = None,
                 tol: float = 0.01) -> list[SceneElement]:
    """Compose a named part's scene: imports via cadlib.registry, builds
    once, and wraps the composers above. The shared entrypoint for
    cadlib.scenebuild (and any future polyscope-free consumer) — polyview
    itself calls the lower-level composers directly since it already has
    the module hot-reloaded."""
    from cadlib import registry

    mod = registry.load_part(part_name)
    obj = mod.build()
    V, F = _to_arrays(obj, tol)
    refs = _stl_refs(mod)

    if mode == "full":
        return _compose_full(V, F, mod, refs, tol, components=True)

    if mode == "overage":
        use_t = DEFAULT_OVERAGE_T if t is None else t
        elements = _compose_overage(V, F, mod, refs, use_t)
        if elements is None:
            raise SceneError("no STL reference for overage")
        return elements

    raise SceneError(f"unknown scene mode: {mode!r}")
