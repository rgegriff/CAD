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
    group: str | None = None       # parent group path (see compose_steps); None = top level


def _slug(name: str) -> str:
    """Filesystem-safe, URL-safe key for a scene element name: ':', '+',
    '#', and '/' -> '_'. Keys flow into `{key}.glb` filenames and
    `/parts/{part}/scene/{key}.glb?...` URLs (see cadlib.scenebuild,
    cadlib.serve) -- '#' would start a URL fragment (silently swallowing
    everything after it, suffix and query alike) and '/' would introduce
    a spurious path segment; both show up in a `compose_steps` path once
    a repeated node name picks up a running `#i` suffix."""
    return name.replace(":", "_").replace("+", "_").replace("#", "_").replace("/", "_")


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


def _path_segments(children: list) -> dict[int, str]:
    """`id(child) -> path segment` for one node's children: a bare name,
    unless it repeats among siblings, in which case every occurrence of
    that name gets a running `f"{name}#{i}"` suffix (0-based, in sibling
    order) so sibling paths stay unique -- the common case is a trunk
    variable rebound step after step (`body`, `body`, `body`, ...)."""
    groups: dict[str, list] = {}
    for child in children:
        groups.setdefault(child.name, []).append(child)
    segments: dict[int, str] = {}
    for name, nodes in groups.items():
        if len(nodes) == 1:
            segments[id(nodes[0])] = name
        else:
            for i, node in enumerate(nodes):
                segments[id(node)] = f"{name}#{i}"
    return segments


def compose_steps(res, tol: float) -> list[SceneElement]:
    """Compose a captured feature tree (`res`: a `steps.CaptureResult`,
    duck-typed as `res.root`/`res.unmatched` -- this module never imports
    `cadlib.steps`) into scene elements, one per node that actually
    carries a shape (a node that never executed, or a `root`/`loop`
    collapse node with no shape of its own, is skipped -- but its
    children are still walked, since a shape can live deeper).

    A node's `shape` can also be a `cq.Workplane` whose `.val()` is not a
    `cq.Shape` at all -- the `wp = cq.Workplane("XZ", origin=...)` idiom
    used purely to relocate a later `copyWorkplane(wp)`, whose own `.val()`
    is a bare `cq.Vector`. Such a node is captured (it *is* a real, bound
    local) but is not tessellatable, so it is skipped here the same as an
    unexecuted node -- again with its children still walked.

    Element `name` is the node's `/`-joined path from the root (e.g.
    `"build/body#1/fin"`); `group` is the parent node's own path (`None`
    only for would-be top-level elements -- in practice every element is
    at least one level under the root function's own name). A name
    repeated among siblings -- the trunk variable rebound step after step
    -- gets a running `#i` suffix so paths stay unique; see
    `_path_segments`.

    A "trunk" node is a `step`/`call`-kind node that is a direct child of
    a `root` or `call` node -- i.e. an accumulator's own rebinding
    (`step`), or a bare public-helper call reassigned onto it (`call`),
    at the top level of `build` itself or of an expanded callee's own
    body. By construction (`cadlib.stepplan`) a `step`-kind node is
    *always* a direct child of the function it belongs to -- it is never
    nested as someone else's operand -- so this structural check reliably
    picks out accumulator states without this module needing to know
    which name is "the accumulator". Trunk nodes render GREY; everything
    else (operands, loop/iter leaves, and a `call`-kind node consumed as
    someone else's operand) is PALETTE-colored, cycling in depth-first
    order. Every element starts disabled (`alpha=0.6`) except the LAST
    trunk child of `res.root` itself -- not any expanded callee's own
    trunk -- since that final state is "the part" as actually returned.

    A build with no `step`/`call`-kind child of `res.root` at all (e.g. a
    trunk whose final rebinding happens inside a `for` loop, collapsing
    to `loop`/`iter` kind, combined with a bare-name `return`) has no
    candidate for that last rule -- without a fallback, every element
    would open disabled. In that case `res.root` itself -- its shape is
    `build()`'s actual return value, see `steps.capture_module` -- is
    emitted specially: opaque (`alpha=1.0`) GREY and enabled, so every
    part still opens with something visible by default. When a normal
    trunk child *is* found, root is left to fall through the generic
    rule above like any other node (root's own `kind` is never `step`/
    `call`, so it never counts as trunk itself, and is rarely the thing
    a caller wants highlighted when a real trunk breakdown exists).

    Trunk candidates are further restricted to those with a bound shape:
    `body = body.cut(x)` inside an untaken `if` branch is still a `step`-
    kind direct child of root by construction, but it never executed, so
    picking it as "the last trunk step" would enable nothing (its own
    shape is `None`, so it renders nothing) while also suppressing the
    root fallback above (since a trunk child *was* found) -- the worst of
    both, a blank scene. Requiring `c.shape is not None` here means the
    last rule always lands on a step that actually ran, and the untaken-
    branch case falls through to the root fallback when even the LAST
    trunk child in source order never executed.
    """
    root_trunk = [c for c in res.root.children
                  if c.kind in ("step", "call") and c.shape is not None]
    last_trunk_id = id(root_trunk[-1]) if root_trunk else None
    no_root_trunk = last_trunk_id is None

    elements: list[SceneElement] = []
    palette_idx = 0

    def walk(node, path: str, parent_kind: str, group: str | None) -> None:
        nonlocal palette_idx
        shape = node.shape
        val = shape.val() if isinstance(shape, cq.Workplane) else shape
        tessellatable = shape is not None and isinstance(val, cq.Shape)
        if tessellatable:
            verts, faces = _to_arrays(node.shape, tol)
            if no_root_trunk and node is res.root:
                color, alpha, enabled = GREY, 1.0, True
            else:
                is_trunk = node.kind in ("step", "call") and parent_kind in ("root", "call")
                if is_trunk:
                    color = GREY
                else:
                    color = PALETTE[palette_idx % len(PALETTE)]
                    palette_idx += 1
                alpha, enabled = 0.6, id(node) == last_trunk_id
            elements.append(SceneElement(
                key=_slug(path.replace("/", "_")), name=path,
                verts=verts, faces=faces, color=color, alpha=alpha,
                enabled=enabled, group=group,
            ))
        segments = _path_segments(node.children)
        for child in node.children:
            walk(child, f"{path}/{segments[id(child)]}", node.kind, path)

    walk(res.root, res.root.name, "", None)
    return elements
