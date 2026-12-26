#!/usr/bin/env python3
"""HDR10 (PQ, BT.2020) phone footage -> Rec.709 with a film-style shoulder, as a .cube.   hdr_lut.py OUT.cube [EV]

Exposure (EV) is applied in scene light, before the curve, so pulling a bright sky down brings its detail back instead of
turning it grey. Identity up to 35 % linear, then a log shoulder that lands 1000 nits on white. Replaces zscale+mobius
(npl=203), which clipped sunsets, bright clouds and fire."""
import sys, numpy as np
M1, M2, C1, C2, C3 = 2610 / 16384, 2523 / 32, 3424 / 4096, 2413 / 128, 2392 / 128
TO709 = np.array([[1.6605, -.5876, -.0728], [-.1246, 1.1329, -.0083], [-.0182, -.1006, 1.1187]])
A, WHITE = .35, 1000 / 203
_k = 1.0
for _ in range(60): _k = np.log(1 + _k * (WHITE - A)) / (1 - A)          # slope 1 where the shoulder starts

def shoulder(x): return np.where(x < A, x, A + (1 - A) * np.log(1 + _k * np.maximum(x - A, 0)) / np.log(1 + _k * (WHITE - A)))

def convert(pq, ev=0.):
    p = np.clip(pq, 0, 1) ** (1 / M2); nits = (np.maximum(p - C1, 0) / (C2 - C3 * p)) ** (1 / M1) * 1e4
    x = nits / 203 * 2 ** ev @ TO709.T
    lo = np.minimum(x.min(-1, keepdims=True), 0); y = np.maximum(x @ [.2126, .7152, .0722], 0)[..., None]
    x = y + (x - y) * (y / np.maximum(y - lo, 1e-9))                                # out-of-gamut colours: pull toward grey, don't clip
    n = np.maximum(x.max(-1, keepdims=True), 1e-9)
    return np.clip(.6 * x * shoulder(n) / n + .4 * shoulder(x), 0, 1) ** (1 / 2.4)   # 60 % hue-preserving, 40 % film-like bleach

def write(path, ev=0., n=65):
    g = np.linspace(0, 1, n); b, gg, r = np.meshgrid(g, g, g, indexing='ij')
    with open(path, 'w') as f:
        f.write(f'TITLE "PQ2020 to 709 film EV{ev:+.2f}"\nLUT_3D_SIZE {n}\n'); np.savetxt(f, convert(np.stack([r, gg, b], -1).reshape(-1, 3), ev), '%.6f')

if __name__ == '__main__': write(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0.)
