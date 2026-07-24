"""Plot labeled 2D section profiles of the Gen7 base + dump a line/arc recipe.

Loops are segmented with cadlib.fitting.fit_polyline, so rounds come back as
arcs with real radii (mapping onto threePointArc / fillet) instead of chord
vertices baked into the profile table.
"""
import sys

import matplotlib
import numpy as np
import trimesh

matplotlib.use('Agg')
import matplotlib.pyplot as plt

from cadlib.fitting import describe_segments, fit_polyline

m = trimesh.load_mesh('references/herome_gen7_universal_base_v2.stl')
lo, hi = m.bounds
m.apply_translation((-(lo[0]+hi[0])/2, -(lo[1]+hi[1])/2, 0))

AX = {'x': (np.array([1.,0,0]), np.array([0,1.,0]), np.array([0,0,1.]), 'y', 'z'),
      'y': (np.array([0,1.,0]), np.array([1.,0,0]), np.array([0,0,1.]), 'x', 'z'),
      'z': (np.array([0,0,1.]), np.array([1.,0,0]), np.array([0,1.,0]), 'x', 'y')}

out = 'build'
axis, dist = sys.argv[1], float(sys.argv[2])
Nv, U, V, ul, vl = AX[axis]
sec = m.section(plane_origin=Nv * dist, plane_normal=Nv)
fig, ax = plt.subplots(figsize=(14, 14))
for ent_pts in sec.discrete:
    p = np.c_[ent_pts @ U, ent_pts @ V]
    segs = fit_polyline(p, tol=0.05)
    ax.plot(p[:, 0], p[:, 1], '-', lw=0.8)
    if len(segs) <= 40:
        n_arc = sum(1 for s in segs if s[0] == 'arc')
        print(f"loop ({len(p)} pts): {len(segs) - n_arc} lines + {n_arc} arcs")
        for line in describe_segments(segs):
            print("  " + line)
        for s in segs:
            if s[0] == 'arc':
                _, a, mid, b, c, r, sweep = s
                ax.plot(*zip(a, mid, b), 'r.', ms=5)
                ax.annotate(f"r{r:.1f}", mid, fontsize=7, color='red')
            else:
                ax.plot(*zip(s[1], s[2]), 'b.', ms=4)
ax.set_xlabel(ul); ax.set_ylabel(vl)
ax.grid(True, which='both', lw=0.3)
ylo, yhi = ax.get_ylim()
ax.set_xticks(np.arange(-28, 29, 2)); ax.set_yticks(np.arange(np.floor(ylo), yhi + 1, 2))
ax.set_xticks(np.arange(-28, 29, 1), minor=True)
ax.set_yticks(np.arange(np.floor(ylo), yhi + 1, 1), minor=True)
ax.set_aspect('equal')
ax.set_title(f"{axis}={dist}")
plt.tight_layout()
plt.savefig(f"{out}/sec_{axis}_{dist}.png", dpi=100)
print(f"saved {out}/sec_{axis}_{dist}.png")
