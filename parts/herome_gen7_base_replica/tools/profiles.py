"""Plot labeled 2D section profiles of the Gen7 base + dump simplified vertices."""
import sys
import trimesh, numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

m = trimesh.load_mesh('references/herome_gen7_universal_base_v2.stl')
lo, hi = m.bounds
m.apply_translation((-(lo[0]+hi[0])/2, -(lo[1]+hi[1])/2, 0))

AX = {'x': (np.array([1.,0,0]), np.array([0,1.,0]), np.array([0,0,1.]), 'y', 'z'),
      'y': (np.array([0,1.,0]), np.array([1.,0,0]), np.array([0,0,1.]), 'x', 'z'),
      'z': (np.array([0,0,1.]), np.array([1.,0,0]), np.array([0,1.,0]), 'x', 'y')}

def simplify(p, tol=0.05):
    """Drop collinear points (perpendicular distance < tol)."""
    keep = [0]
    i = 0
    while i < len(p) - 1:
        j = i + 2
        while j <= len(p) - 1:
            seg = p[j] - p[i]
            L = np.linalg.norm(seg)
            d = np.abs(np.cross(p[i+1:j] - p[i], seg / L)) if L else 1e9
            if np.max(d) > tol:
                break
            j += 1
        keep.append(j - 1)
        i = j - 1
    return p[keep]

out = 'build'
axis, dist = sys.argv[1], float(sys.argv[2])
Nv, U, V, ul, vl = AX[axis]
sec = m.section(plane_origin=Nv * dist, plane_normal=Nv)
fig, ax = plt.subplots(figsize=(14, 14))
for ent_pts in sec.discrete:
    p = np.c_[ent_pts @ U, ent_pts @ V]
    s = simplify(p)
    ax.plot(p[:, 0], p[:, 1], '-', lw=0.8)
    if len(s) <= 60:
        ax.plot(s[:, 0], s[:, 1], 'r.', ms=4)
        print(f"loop ({len(p)}->{len(s)} pts):")
        print("  " + " ".join(f"({a:.2f},{b:.2f})" for a, b in s[:-1]))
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
