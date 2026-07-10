"""Build the replica and report deviation vs the kit STL."""
import time
import numpy as np
import trimesh
import cadquery as cq

t0 = time.time()
from parts.herome_gen7_base_replica import build
rep = build()
print(f"build: {time.time()-t0:.1f}s  valid={rep.val().isValid()}")

vs, ts = rep.val().tessellate(0.1)
rm = trimesh.Trimesh(vertices=[(v.x, v.y, v.z) for v in vs], faces=ts, process=True)
print("replica bounds:", rm.bounds.round(2).tolist(), "volume:", round(rm.volume, 0))

om = trimesh.load_mesh('references/herome_gen7_universal_base_v2.stl')
lo, hi = om.bounds
om.apply_translation((-(lo[0]+hi[0])/2, -(lo[1]+hi[1])/2, 0))
print("original bounds:", om.bounds.round(2).tolist(), "volume:", round(om.volume, 0))

# sample points on each surface, measure distance to the other
for name, src, dst in (("orig->replica", om, rm), ("replica->orig", rm, om)):
    pts = src.sample(20000)
    d = np.abs(trimesh.proximity.signed_distance(dst, pts))
    q = np.percentile(d, [50, 90, 95, 99, 100])
    print(f"{name}: p50={q[0]:.2f} p90={q[1]:.2f} p95={q[2]:.2f} "
          f"p99={q[3]:.2f} max={q[4]:.2f}  frac>0.5mm={np.mean(d>0.5)*100:.1f}%")

rm.export('build/replica.stl')
print("exported replica.stl")

# deviation heatmap: original mesh colored by distance to replica, 4 views
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

pts = om.triangles_center
d = np.abs(trimesh.proximity.signed_distance(rm, pts))
out = 'build'
fig = plt.figure(figsize=(16, 16))
for i, (elev, azim, name) in enumerate(
        [(20, -60, 'front-left'), (20, 120, 'back-right'),
         (-30, -90, 'below-front'), (-30, 90, 'below-back')]):
    ax = fig.add_subplot(2, 2, i + 1, projection='3d')
    colors = plt.cm.inferno(np.clip(d / 2.5, 0, 1))
    pc = Poly3DCollection(om.vertices[om.faces], facecolors=colors, edgecolor='none')
    ax.add_collection3d(pc)
    ax.set_xlim(-28, 28); ax.set_ylim(-28, 28); ax.set_zlim(18, 74)
    ax.view_init(elev=elev, azim=azim); ax.set_box_aspect((1, 1, 1))
    ax.set_title(f"{name} (black=0, yellow>=2.5mm)")
plt.tight_layout()
plt.savefig(f'{out}/deviation.png', dpi=80)
print("saved deviation.png; worst orig-side points:")
idx = np.argsort(-d)[:12]
for i in idx:
    print("  ", pts[i].round(1), round(d[i], 2))
