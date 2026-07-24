"""`cad diff` — signed, clustered, attributed deviation vs the reference STL.

Where compare-style tooling grades a replica (percentiles), this diagnoses
it: two manifold booleans split the disagreement into material the replica
ADDED (replica − kit) and material it's MISSING (kit − replica). The unit of
reporting is a *site*, not a connected blob: thin tessellation films along
shared surfaces bridge every defect in a region into one mega-blob, so blobs
are decomposed into connected patches of faces deeper than the threshold —
how far the error protrudes from the other surface. Each site is attributed
against the part's components(): which solids contain it, and which are
nearby (the cut that stopped short, the gut that came up short).
"""

from __future__ import annotations

import numpy as np


def part_meshes(name: str, tess: float = 0.05, center: str = "xy"):
    """(replica_mesh, kit_mesh, module) for a registered part."""
    from . import registry
    from .meshops import _cq_as_trimesh, _stl_as_trimesh

    mod = registry.load_part(name)
    refs = [r for r in getattr(mod, "REFERENCES", []) if r.lower().endswith(".stl")]
    if not refs:
        raise ValueError(f"part '{name}' declares no STL in REFERENCES")
    rep = _cq_as_trimesh(mod.build(), tess)
    kit = _stl_as_trimesh(refs[0], center=center)
    return rep, kit, mod


def signed_diff(rep, kit):
    """(added, missing) meshes: replica−kit and kit−replica."""
    import trimesh

    added = trimesh.boolean.difference([rep, kit], engine="manifold", check_volume=False)
    missing = trimesh.boolean.difference([kit, rep], engine="manifold", check_volume=False)
    return added, missing


def sites(diff_mesh, other, min_depth=0.15, min_area=0.5):
    """Defect sites in a signed-diff mesh.

    Split into connected bodies for volume context, then within each body
    keep only faces whose distance to `other` is >= min_depth and split
    THOSE into connected patches. A patch is one place the geometry is
    genuinely wrong; the shallow film that connected it to everything else
    is gone. Returns dicts: mesh, area, depth, centroid, probe (an interior
    point for containment tests), blob_volume.
    """
    import trimesh

    out = []
    if diff_mesh is None or len(diff_mesh.faces) == 0:
        return out
    pq = trimesh.proximity.ProximityQuery(other)
    for body in diff_mesh.split(only_watertight=False):
        vol = abs(body.volume)
        closest, dist, _ = pq.on_surface(body.triangles_center)
        core = np.where(dist >= min_depth)[0]
        if not len(core):
            continue
        sub = body.submesh([core], append=True)
        for patch in sub.split(only_watertight=False):
            pc = patch.triangles_center
            pclosest, pdist, _ = pq.on_surface(pc)
            depth = float(pdist.max())
            area = float(patch.area)
            if area < min_area and depth < 3 * min_depth:
                continue
            k = int(pdist.argmax())
            w = patch.area_faces / patch.area
            out.append(dict(
                mesh=patch, area=area, depth=depth,
                centroid=(pc * w[:, None]).sum(axis=0),
                # halfway from the deepest face toward its foot on the other
                # surface = the middle of the added/missing slab
                probe=(pc[k] + pclosest[k]) / 2,
                blob_volume=float(vol),
            ))
    out.sort(key=lambda s: -s["depth"] * s["area"])
    return out


def component_meshes(mod, tess=0.1):
    """Tessellate the part's components() for containment/nearness tests."""
    import cadquery as cq

    from .meshops import _cq_as_trimesh

    if not hasattr(mod, "components"):
        return {}
    out = {}
    for name, v in mod.components().items():
        items = v if isinstance(v, list) else [v]
        comp = cq.Compound.makeCompound(
            [x.val() if isinstance(x, cq.Workplane) else x for x in items]
        )
        out[name] = _cq_as_trimesh(comp, tess)
    return out


def attribute(site, comps, near_max=3.0):
    """inside: components containing the site's probe point; near: the
    closest others within near_max mm — for an ADDED site that's the cut
    that stopped short, for a MISSING one the gut that came up short."""
    import trimesh

    pt = site["probe"]
    inside, near = [], []
    for name, cm in comps.items():
        try:
            if cm.contains([pt])[0]:
                inside.append(name)
                continue
        except Exception:
            pass
        _, dist, _ = trimesh.proximity.ProximityQuery(cm).on_surface(pt[None])
        if dist[0] <= near_max:
            near.append((float(dist[0]), name))
    near.sort()
    site["inside"] = inside
    site["near"] = near[:2]
    return site


def _similar(a, b):
    """Mirrored or repeated instances of the same defect."""
    ca, cb = a["centroid"], b["centroid"]
    if a.get("inside") != b.get("inside"):
        return False
    if max(a["depth"], b["depth"]) > 1.6 * min(a["depth"], b["depth"]) + 0.1:
        return False
    if max(a["area"], b["area"]) > 2.5 * min(a["area"], b["area"]) + 1.0:
        return False
    mirror = abs(ca[0] + cb[0]) < 1.5 and abs(ca[1] - cb[1]) < 1.5 and abs(ca[2] - cb[2]) < 1.5
    repeat = np.linalg.norm(ca - cb) < 6.0
    return mirror or repeat


def group_sites(items):
    groups = []
    for s in items:
        for g in groups:
            if _similar(g[0], s):
                g.append(s)
                break
        else:
            groups.append([s])
    return groups


def run(name: str, tess=0.05, min_depth=0.15) -> tuple[str, dict]:
    """Full pipeline for the CLI. Returns (report_text, raw)."""
    rep, kit, mod = part_meshes(name, tess=tess)
    added, missing = signed_diff(rep, kit)
    comps = component_meshes(mod)
    raw = {}
    lines = [
        f"{name} vs {mod.REFERENCES[0]}",
        f"replica volume {rep.volume:.0f} mm3, kit {kit.volume:.0f} mm3 "
        f"({(rep.volume / kit.volume - 1) * 100:+.1f}%)",
        "",
    ]
    for label, dm, other in (("ADDED", added, kit), ("MISSING", missing, rep)):
        sl = [attribute(s, comps) for s in sites(dm, other, min_depth=min_depth)]
        raw[label] = sl
        vol = abs(dm.volume) if dm is not None and len(dm.faces) else 0.0
        lines.append(f"-- {label}: {vol:.1f} mm3 total, "
                     f"{len(sl)} sites deeper than {min_depth}mm --")
        for g in group_sites(sl):
            s = g[0]
            c = s["centroid"]
            lines.append(
                f"  depth {s['depth']:5.2f}  area {s['area']:7.1f} mm2  "
                f"at ({c[0]:6.1f},{c[1]:6.1f},{c[2]:6.1f})"
            )
            attr = []
            if s["inside"]:
                attr.append("inside: " + ", ".join(s["inside"]))
            if s["near"]:
                attr.append("near: " + ", ".join(f"{n} ({d:.1f}mm)" for d, n in s["near"]))
            if attr:
                lines.append("      " + "   ".join(attr))
            if len(g) > 1:
                lines.append(f"      -> {len(g) - 1} more mirrored/similar")
        lines.append("")
    return "\n".join(lines), raw
