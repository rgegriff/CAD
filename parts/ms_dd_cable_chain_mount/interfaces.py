"""Interface spec for ms_dd_cable_chain_mount.

What must stay true for the part to work: the two Ø8.0 snap arches seat
the X-gantry V-wheel barrel nuts at 40.0mm pitch, the clevis pin sockets
go through both side plates, a zip tie threads every tunnel under the
cable bed, and cablechain_link_v4 seats in the pocket without touching.

The link pose: pin axis on the clevis axis (pivot (0,-8,6) -> (7,0,137.95)),
hook tower flipped outward, body swung 45deg up out of the mouth — mid
service range; the seat is overlap-free from -15deg to +75deg.
"""

from cadlib.verify import ClearReq, HoleReq, ReachReq

_R = 0.70710678
_LINK_POSE = (0.0, -_R, _R, -2.8995,
              1.0, 0.0, 0.0, 0.0,
              0.0, _R, _R, 139.3642,
              0.0, 0.0, 0.0, 1.0)

_BARRELS = ((-26.87, 55.05), (13.13, 55.05))     # 40.00mm pitch
_ZIPTIES = ((23.71, 109.01), (20.90, 115.93), (17.41, 121.99), (12.27, 128.32))

CHECKS = [
    HoleReq(at=(7.001, -10.401, 137.953), axis=(0.0, 1.0, 0.0), r=1.82,
            status="THROUGH", min_depth=1.0, label="clevis_m3_back"),
    HoleReq(at=(7.0, 11.999, 137.955), axis=(0.0, 1.0, 0.0), r=1.80,
            status="THROUGH", min_depth=1.1, label="clevis_m3_front"),
] + [
    # barrel-nut seats: an Ø7.7 gauge pin must pass the arch end to end
    ReachReq(start=(x, -14.0, z), axis=(0.0, 1.0, 0.0), r=3.85, length=16.0,
             label=f"barrel_arch@x{x:+.0f}")
    for x, z in _BARRELS
] + [
    # V-wheel keep-out: with the 8mm-bar remix the rollers spin in the
    # freed y band — a wheel-sized disc must sweep clear at each barrel
    ReachReq(start=(x, -4.2, z), axis=(0.0, 1.0, 0.0), r=12.3, length=4.6,
             label=f"wheel_disc@x{x:+.0f}")
    for x, z in _BARRELS
] + [
    # zip-tie tunnels: a rolled tie (~Ø1.9) threads the sealed straight
    # section under the bed (the mouth ramps flare past +-3.2, where a
    # real tie flexes — a straight gauge pin can't follow them)
    ReachReq(start=(x, -3.0, z), axis=(0.0, 1.0, 0.0), r=0.95, length=6.0,
             label=f"ziptie@z{z:.0f}")
    for x, z in _ZIPTIES
] + [
    ClearReq(partner="build/cablechain_link_v4.stl", transform=_LINK_POSE,
             max_overlap=0.3, label="chain_link_seated@45deg"),
]
