# Probing a donor mesh: practices that survived contact

Companion to `remodel-process.md`, which covers the whole remodel loop. This
one is only about the *measure* and *verify* halves — how to ask a mesh a
question and get an answer you can trust.

Every rule here is in because breaking it cost rework on the IKEA Lack IL2
fork. The numbers are the real ones, kept so the rules stay arguable rather
than becoming folklore.

---

## 1. The default probe is point containment, not outline tracing

`cad profile` gives you lines and arcs, which is exactly what you want for
*building* a wire. It is a poor way to *read* a shape: a traced loop's
winding order is ambiguous, so you cannot tell material from void by reading
the point list.

Reading `cornerpart_rear`'s z=45 section, I concluded twice — backwards both
times — that its 14 mm features were structural webs. They were the O15
bores. A containment grid settled it in one run.

```python
from cadlib.meshops import _stl_as_trimesh
kit = _stl_as_trimesh(donor("cornerpart_rear"), center="xy")
pts = np.array([(x, y, z) for y in ys for x in xs])
occ = kit.contains(pts).reshape(len(ys), len(xs))
# then print '#' for solid, '.' for void and LOOK at it
```

Print the grid as ASCII and read it with your eyes. It is the single highest
value-per-line tool in this repo, and it has never once been ambiguous.

## 2. Probe the whole part, not a convenient window

Derive probe bounds from the bounding box. Never from what you were last
looking at.

I swept `cornerpart_w_hinge` over y -22..7 and reported "donor and mine agree
at every depth". The part reaches y=21. There was a 0.15 mm skin across the
whole +y face that the sweep never touched, and I told George twice that his
report was a design request rather than a defect. It was a defect.

```python
lo, hi = mesh.bounds
ys = np.arange(lo[1] - 1, hi[1] + 1, step)   # +/- 1 so faces are bracketed
```

## 3. Report contiguous runs, never min/max

`min(void) .. max(void)` silently merges everything between two voids into
one, hiding any solid in the middle.

Probing down through the hinge recess this reported "void z 34.25..53.75",
which reads as *punches clean through the part*. The truth was void 34.25 to
47.00, then 6 mm of solid, then void again above the part. Two features and
a cap, reported as one hole.

```python
def runs(occ, vals):
    out, cur = [], None
    for v, solid in zip(vals, occ):
        if not solid:
            cur = v if cur is None else cur
        elif cur is not None:
            out.append((cur, v)); cur = None
    if cur is not None:
        out.append((cur, vals[-1]))
    return out
```

## 4. Match the sampling step to the tolerance you care about

A grid coarser than the feature rounds its extents *inward*, and the error is
systematic rather than noisy.

A 0.5 mm grid measured the hinge recess as 12.0 x 12.0. I modelled that, and
ADDED got worse — 1040 to 1251 mm3. At 0.05 mm it is 12.50 wide and 12.70
tall. Use a coarse grid to find features and a fine walk to size them.

## 5. Volume is not shape

The most expensive lesson here, and it caught me twice.

`cornerpart_rear` sat within **2.4% on volume while 32 cm3 of its material
was in the wrong place** — a uniform post where the donor is a stepped
pedestal. Later, applying that part's 45 degree top cut to
`cornerpart_w_hinge` moved volume from +2.3% to +0.3% *and made the shape
wrong*; George spotted it on sight. I had used the volume improvement as
confirmation.

Volume is a weak scalar summary of a 3D difference. Use `cad diff`'s ADDED
and MISSING **site lists** — position, depth, area — and account for every
site. A part is right when each remaining site has a name.

## 6. A valid solid with the right envelope proves almost nothing

These all passed validity, bounding box AND volume checks in this project:

- five O15 bores that cut nothing, because the cutter was built at the origin
  and extruded away from the part
- three screws that cut nothing, because the plane sat on the far face
- a magnet pocket that cut nothing, because it cut down into an empty gap
- every `mirrored()` in the package flipping the wrong axis
- two countersinks opening on the wrong side of their plate
- the entire large-bore set missing from a part, because the cut sat after an
  early `return`

Write guards that ask the question directly:

- **is this point inside a void?** — the only check that catches a hole that
  did not cut. Counting round faces does not: a fillet is a `CYLINDER` face
  too, so a part whose every pocket failed still passes on its corner rounds.
- **is this point solid?** — the mirror image, for features invented where the
  donor has none.
- **which axis does the mirror flip?** — compare signed bounds. The flipped
  axis is negated, the other two untouched.
- **compare hole *stacks*, not just diameters** — bore-then-taper vs
  taper-then-bore is the difference between a countersink on the near face
  and one on the far face, and nothing else reveals it.

## 7. Cutters must overshoot the faces they exit

Stopping a cutter exactly on a face leaves a sliver of material, and a sliver
means it is not a hole. The recess cutter started at y=3.80 where the face is
at 4.00; the pin bore stopped at -20.0 where the face is at -21.0. Both
looked complete in every summary.

Overshoot on purpose, and only stop short where the donor deliberately does —
that pin bore *is* blind at its far end, leaving ~1 mm that retains the rod.

## 8. Know which way a cut runs before you place its plane

`cutBlind` and `cskHole` run along **-normal**. Named planes and their
normals:

    XY -> +Z     YX -> -Z
    YZ -> +X     ZY -> -X
    ZX -> +Y     XZ -> -Y

So the plane goes on the face you drive *from*, with its normal pointing out
of the material. Get it backwards and the tool cuts into open air: valid
part, no hole, no complaint.

The plane's *name* also gives its local axis order, which is easy to trip
over when placing points: on `XZ` a point is `(x, z)`, but on `ZX` it is
`(z, x)`. Verified rather than remembered:

```python
for n in ("XY", "YX", "YZ", "ZY", "ZX", "XZ"):
    pl = cq.Workplane(n).plane
    print(n, pl.zDir, pl.xDir)
```

## 9. `cad diff` only means something if both parts share a frame

It XY-centres the *donor* mesh and leaves Z alone, comparing against your
part as built. A part in a different frame reports 100% added AND 100%
missing — two solids that never overlap — which looks like catastrophic
shape error and says nothing at all. It is also why a gold reference overlay
in polyview can read as two unrelated lumps.

`sections.in_donor_frame()` handles it; `DONOR_Z` records each donor's own
datum, because half these parts hang down from z=0 and half stand up from it.

Which end you datum matters too: datuming `acrylic_glass_holder` from the
bottom rather than the top put its boss and all four screws on the donor's
and left the growth at the finger — mean deviation 0.089 mm against 0.458.

## 10. Symmetry is a sharper probe than the donor diff

If a part has a symmetry, testing it points at *which feature* is wrong
rather than just where the two solids differ.

`cornerpart_rear` is mirror-symmetric about its XZ diagonal, `(x, y, z) ->
(z + x0, y, x - x0)`. Sampled on a 2 mm grid the donor breaks that mirror at
0 points of 31941; ours broke it at 632. Chasing those down found that the
two panel slots are one feature seen twice, so widening one and not the other
had silently broken the part. Deriving one half from the other made a whole
class of drift impossible.

## 11. Tool output has its own axis order — check it against a direct measure

`cad holes` reported the hinge recess as "12.70 x 12.50". I mapped that to
w->x, h->z. It is the other way round: 12.50 in x, 12.70 in z. One direct
walk of each axis would have caught it, and did, eventually.

## 12. Containment is nondeterministic at the surface

`trimesh.contains` ray-casts, so points lying exactly on a face can flip
between runs. The symmetry-break count for one unchanged mesh moved between 0
and 66 across runs — worth about +/-60 on a 32k-point grid.

Consequences: sample *just inside* a face rather than on it (y=3.0, not
y=4.0), and do not quote small counts as exact. I reported "0 points break
the mirror" as a hard figure; it was noise around zero.

## 13. Disagreement is misalignment until you have ruled misalignment out

Two orientations of one part look like two different parts to any comparison
that does not search over rigid motions. Rule out pose before concluding
shape.

Our ZY-mirrored cornerpart agreed only 60.5% with the donor's mirrored twin,
and a second, independent check — which side the pin bore sat on — agreed
that they were reversed. Both were right about what they measured and both
conclusions were wrong: the two are the same physical part, because a mirror
composed with a half turn is another mirror.

    Rz180 . mirror("XZ")  ==  mirror("ZY")

Spin the reference 180 about Z and agreement goes to 98.4%. `cad diff` went
from ADDED 34068 to 850.8.

Note that adding a second independent probe did not save me here — it
confirmed the same misreading from a different angle, because both probes
assumed the pose. Independence in the *measurement* is not independence in
the *assumption*. When two parts differ everywhere, try the handful of rigid
motions before believing it.

---

## Checklist

Before believing a measurement:

- [ ] containment grid, not a traced outline
- [ ] bounds from the bbox, padded past every face
- [ ] contiguous runs, not min/max
- [ ] step finer than the tolerance being claimed
- [ ] sampled just inside faces, not on them

Before believing a part is right:

- [ ] every ADDED and MISSING site named, not just the total
- [ ] each intended difference identified as such
- [ ] voids probed where holes should be, solids where they should not
- [ ] hole stacks compared, not just diameters
- [ ] mirror axis checked by signed bounds
- [ ] any symmetry the part has, tested
