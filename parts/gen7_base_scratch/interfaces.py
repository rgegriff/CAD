"""Interface spec for gen7_base_scratch — generated from the reference census.

Statuses are AS MEASURED on the reference mesh: they encode what the
original part does, which is the requirement until a human documents a
deliberate deviation. Add ReachReq/ClearReq as purposes get established.
"""

from cadlib.verify import HoleReq

CHECKS = [
    HoleReq(at=(-6.999, -17.571, 47.243), axis=(0.0, -0.938, 0.346), r=1.54, status="THROUGH", min_depth=0.3, label="g0_aux_through"),
    HoleReq(at=(6.999, -17.623, 47.103), axis=(0.0, -0.938, 0.346), r=1.54, status="THROUGH", min_depth=0.0, label="g0_aux_through"),
    HoleReq(at=(-16.002, -24.172, 29.615), axis=(0.0, -0.938, 0.346), r=2.06, status="BLIND", min_depth=5.9, label="g1_aux_blind"),
    HoleReq(at=(16.001, -24.172, 29.615), axis=(0.0, -0.938, 0.346), r=2.06, status="BLIND", min_depth=5.9, label="g1_aux_blind"),
    HoleReq(at=(16.002, -13.204, 59.675), axis=(0.0, -0.938, 0.346), r=2.06, status="BLIND", min_depth=5.9, label="g2_aux_blind"),
    HoleReq(at=(-16.002, -13.203, 59.678), axis=(0.0, -0.938, 0.346), r=2.06, status="BLIND", min_depth=5.9, label="g2_aux_blind"),
    HoleReq(at=(-11.52, -10.896, 35.318), axis=(1.0, 0.0, 0.0), r=2.06, status="BLIND", min_depth=5.4, label="g3_x_blind"),
    HoleReq(at=(17.48, -10.892, 35.318), axis=(1.0, 0.0, 0.0), r=2.06, status="BLIND", min_depth=5.4, label="g3_x_blind"),
    HoleReq(at=(-11.52, -10.894, 28.519), axis=(1.0, 0.0, 0.0), r=2.06, status="BLIND", min_depth=5.4, label="g4_x_blind"),
    HoleReq(at=(17.48, -10.896, 28.521), axis=(1.0, 0.0, 0.0), r=2.06, status="BLIND", min_depth=5.4, label="g4_x_blind"),
    HoleReq(at=(-13.52, 18.109, 47.018), axis=(1.0, 0.0, 0.0), r=2.06, status="THROUGH", min_depth=6.8, label="g5_x_through"),
    HoleReq(at=(20.78, 18.109, 47.018), axis=(1.0, 0.0, 0.0), r=2.06, status="THROUGH", min_depth=6.7, label="g5_x_through"),
    HoleReq(at=(-13.52, 18.109, 29.018), axis=(1.0, 0.0, 0.0), r=2.06, status="THROUGH", min_depth=6.8, label="g6_x_through"),
    HoleReq(at=(20.78, 18.108, 29.02), axis=(1.0, 0.0, 0.0), r=2.06, status="THROUGH", min_depth=6.7, label="g6_x_through"),
    HoleReq(at=(-13.62, 11.661, 42.12), axis=(1.0, 0.0, 0.0), r=2.07, status="THROUGH", min_depth=3.3, label="g7_x_through"),
    HoleReq(at=(17.48, 11.659, 42.12), axis=(1.0, 0.0, 0.0), r=2.06, status="THROUGH", min_depth=3.4, label="g7_x_through"),
    HoleReq(at=(-13.62, 11.66, 35.319), axis=(1.0, 0.0, 0.0), r=2.06, status="THROUGH", min_depth=3.3, label="g8_x_through"),
    HoleReq(at=(17.48, 11.66, 35.319), axis=(1.0, 0.0, 0.0), r=2.06, status="THROUGH", min_depth=3.4, label="g8_x_through"),
    HoleReq(at=(-13.52, 11.658, 28.518), axis=(1.0, 0.0, 0.0), r=2.06, status="THROUGH", min_depth=3.4, label="g9_x_through"),
    HoleReq(at=(17.48, 11.655, 28.521), axis=(1.0, 0.0, 0.0), r=2.06, status="THROUGH", min_depth=3.4, label="g9_x_through"),
    HoleReq(at=(7.002, -14.51, 46.97), axis=(0.0, 1.0, 0.0), r=1.49, status="THROUGH", min_depth=2.1, label="g10_y_through"),
    HoleReq(at=(-7.0, -14.51, 46.972), axis=(0.0, 1.0, 0.0), r=1.49, status="THROUGH", min_depth=2.1, label="g10_y_through"),
    HoleReq(at=(16.0, 25.59, 44.069), axis=(0.0, 1.0, 0.0), r=2.06, status="BLIND", min_depth=4.4, label="g11_y_blind"),
    HoleReq(at=(-16.004, 25.59, 44.067), axis=(0.0, 1.0, 0.0), r=2.06, status="BLIND", min_depth=4.4, label="g11_y_blind"),
    HoleReq(at=(16.002, 25.59, 31.62), axis=(0.0, 1.0, 0.0), r=2.06, status="BLIND", min_depth=4.4, label="g12_y_blind"),
    HoleReq(at=(-16.002, 25.59, 31.618), axis=(0.0, 1.0, 0.0), r=2.06, status="BLIND", min_depth=4.4, label="g12_y_blind"),
    HoleReq(at=(-11.001, -16.594, 30.82), axis=(0.0, 0.0, 1.0), r=2.06, status="BLIND", min_depth=5.4, label="g13_z_blind"),
    HoleReq(at=(11.002, -16.594, 30.82), axis=(0.0, 0.0, 1.0), r=2.06, status="BLIND", min_depth=5.4, label="g13_z_blind"),
    HoleReq(at=(-15.001, -3.926, 63.42), axis=(0.0, 0.0, 1.0), r=2.06, status="BLIND", min_depth=11.5, label="g14_z_blind"),
    HoleReq(at=(15.003, -3.926, 63.42), axis=(0.0, 0.0, 1.0), r=2.06, status="BLIND", min_depth=11.5, label="g14_z_blind"),
]
