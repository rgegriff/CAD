"""Interface spec for the Gen7 base replica — what the part must DO.

Every requirement here is measured kit truth (cad holes on the kit STL,
sections at z=35.32 / y=23) or a mechanical necessity of the assembly
(screw shafts and hex keys must reach). `cad verify herome_gen7_base_replica`
executes the lot. Expected reds are documented inline — they are the open
modeling questions, not surprises.
"""

from cadlib.verify import HoleReq, ReachReq

N = (0.0, -0.93969, 0.34202)   # fan-plate normal (tilted 20 deg)

CHECKS = [
    # -- side bores (top-cap mounting): kit runs them THROUGH into the
    #    relief recess at x=13.58 --
    *[HoleReq(at=(sx * 17.45, 11.66, z), axis=(1, 0, 0), r=2.06,
              status="THROUGH", min_depth=3.5,
              label=f"side bore x{sx:+d} z={z}")
      for sx in (1, -1) for z in (28.52, 35.32, 42.12)],

    # -- and the M3 screws must be able to reach through them into the arch --
    *[ReachReq(start=(sx * 22.0, 11.66, z), axis=(-sx, 0, 0), r=1.5,
               length=12.0, label=f"top-cap screw path x{sx:+d} z={z}")
      for sx in (1, -1) for z in (28.52, 35.32, 42.12)],

    # -- front window inserts (probe mounts): blind in the kit, the bell
    #    wall carries them --
    *[HoleReq(at=(sx * 17.45, -10.89, z), axis=(1, 0, 0), r=2.06,
              status="BLIND", min_depth=5.5,
              label=f"window insert x{sx:+d} z={z}")
      for sx in (1, -1) for z in (28.52, 35.32)],

    # -- wing through-holes (universal mount): 7.2 deep in the kit.
    #    KNOWN RED candidate: the replica census fragments these — part of
    #    the window2/slot/island open question --
    *[HoleReq(at=(sx * 20.82, 18.109, z), axis=(1, 0, 0), r=2.06,
              status="THROUGH", min_depth=6.0,
              label=f"wing hole x{sx:+d} z={z}")
      for sx in (1, -1) for z in (29.02, 47.017)],

    # -- rear-face inserts: BLIND in the kit (5.9 deep).
    #    KNOWN RED: replica slot air currently merges with the bore ends
    #    (the island the slot cut eats) --
    *[HoleReq(at=(sx * 16.0, 25.61, z), axis=(0, 1, 0), r=2.06,
              status="BLIND", min_depth=5.5,
              label=f"rear insert x{sx:+d} z={z}")
      for sx in (1, -1) for z in (31.62, 44.07)],

    # -- fan-corner inserts, drilled along the fan normal --
    *[HoleReq(at=p, axis=N, r=2.06, status="BLIND", min_depth=5.5,
              label=f"fan insert {lbl}")
      for lbl, p in (
          ("+u lower", (16.0, -24.24, 29.62)), ("-u lower", (-16.0, -24.24, 29.62)),
          ("+u upper", (16.0, -13.30, 59.69)), ("-u upper", (-16.0, -13.30, 59.69)),
      )],

    # -- top-block counterbores --
    *[HoleReq(at=(sx * 15.0, -3.925, 63.0), axis=(0, 0, 1), r=2.06,
              status="BLIND", min_depth=9.0, label=f"top counterbore x{sx:+d}")
      for sx in (1, -1)],

    # -- bottom skirt inserts (ball-capped toward the airway) --
    *[HoleReq(at=(sx * 11.0, -16.593, 25.0), axis=(0, 0, 1), r=2.06,
              status="BLIND", min_depth=5.5, label=f"bottom insert x{sx:+d}")
      for sx in (1, -1)],

    # -- hex-key access through the hub wells to the heatsink screws --
    *[ReachReq(start=(sx * 7.0, -20.0, 46.97), axis=(0, 1, 0), r=1.45,
               length=26.0, label=f"hex-key well x{sx:+d}")
      for sx in (1, -1)],

    # ClearReq(partner="references/hmg7_micro_swiss_dd_mk8_top_cap.stl",
    #          transform=(...), label="top cap seats in arch"),
    # ^ needs the assembly pose — George's call (see features.md).
]
