"""Axis-aligned section survey of the Gen7 base: rear columns, top block, bottom."""
import sys
import trimesh, numpy as np

m = trimesh.load_mesh('references/herome_gen7_universal_base_v2.stl')
lo, hi = m.bounds
m.apply_translation((-(lo[0]+hi[0])/2, -(lo[1]+hi[1])/2, 0))

def fit_circle(pts):
    x, y = pts[:, 0], pts[:, 1]
    A = np.c_[2 * x, 2 * y, np.ones(len(x))]
    b = x ** 2 + y ** 2
    c, *_ = np.linalg.lstsq(A, b, rcond=None)
    cx, cy, k = c
    r = np.sqrt(k + cx ** 2 + cy ** 2)
    err = np.abs(np.hypot(x - cx, y - cy) - r).max()
    return cx, cy, r, err

AX = {'x': (np.array([1.,0,0]), np.array([0,1.,0]), np.array([0,0,1.])),
      'y': (np.array([0,1.,0]), np.array([1.,0,0]), np.array([0,0,1.])),
      'z': (np.array([0,0,1.]), np.array([1.,0,0]), np.array([0,1.,0]))}

def describe(axis, dist, verbose=False):
    Nv, U, V = AX[axis]
    sec = m.section(plane_origin=Nv * dist, plane_normal=Nv)
    if sec is None:
        print(f"{axis}={dist}: EMPTY"); return
    print(f"--- {axis}={dist} (u,v = {'yz' if axis=='x' else 'xz' if axis=='y' else 'xy'}) ---")
    loops = []
    for ent_pts in sec.discrete:
        p = np.c_[ent_pts @ U, ent_pts @ V]
        cx, cy, r, err = fit_circle(p)
        bmin, bmax = p.min(axis=0), p.max(axis=0)
        area = 0.5 * abs(np.sum(p[:-1, 0] * p[1:, 1] - p[1:, 0] * p[:-1, 1]))
        if err < 0.08 and len(p) > 8:
            loops.append(f"  CIRCLE r={r:.3f} @({cx:.3f},{cy:.3f})")
        else:
            s = (f"  loop n={len(p)} u=({bmin[0]:.2f},{bmax[0]:.2f}) "
                 f"v=({bmin[1]:.2f},{bmax[1]:.2f}) area={area:.1f}")
            if verbose and len(p) < 60:
                pts = ' '.join(f"({a:.2f},{b:.2f})" for a, b in p[:-1])
                s += "\n    " + pts
            loops.append(s)
    for s in sorted(loops):
        print(s)

if __name__ == '__main__':
    axis = sys.argv[1]
    verbose = '-v' in sys.argv
    for d in [float(t) for t in sys.argv[2:] if t != '-v']:
        describe(axis, d, verbose)
