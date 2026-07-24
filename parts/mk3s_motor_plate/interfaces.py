"""Interface spec for mk3s_motor_plate — generated from the reference census.

Statuses are AS MEASURED on the reference mesh: they encode what the
original part does, which is the requirement until a human documents a
deliberate deviation. Add ReachReq/ClearReq as purposes get established.
"""

from cadlib.verify import HoleReq

CHECKS = [
    HoleReq(at=(-19.0, -19.575, 10.9), axis=(0.0, 0.0, 1.0), r=1.65, status="THROUGH", min_depth=10.4, label="g0_z_through"),
    HoleReq(at=(5.0, -19.575, 10.9), axis=(0.0, 0.0, 1.0), r=1.65, status="THROUGH", min_depth=10.4, label="g1_z_through"),
    HoleReq(at=(12.5, 22.425, 10.9), axis=(0.0, 0.0, 1.0), r=1.65, status="THROUGH", min_depth=10.4, label="g2_z_through"),
    HoleReq(at=(-18.5, -8.575, 6.9), axis=(0.0, 0.0, 1.0), r=1.67, status="THROUGH", min_depth=6.4, label="g3_z_through"),
    HoleReq(at=(12.5, -8.575, 6.9), axis=(0.0, 0.0, 1.0), r=1.67, status="THROUGH", min_depth=6.4, label="g4_z_through"),
    HoleReq(at=(9.0, 7.425, 6.9), axis=(0.0, 0.0, 1.0), r=3.50, status="BLIND", min_depth=0.9, label="g5_z_blind"),
]
