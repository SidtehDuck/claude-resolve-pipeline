#!/usr/bin/env python3
"""Will this LUT hurt the footage?  lutcheck.py look.cube [...]   (or import check(fn) with any rgb->rgb function)

  band    worst jump in a smooth sky / dusk / skin gradient, in 8-bit levels per input level. Clean looks sit under ~2.5; above 4 skies band.
  rev     tone reversals on the grey ramp (a brighter input gets darker). Must be 0.
  crush   input level (0-255) below which everything is the same black.   lift = output black, white = output white
  skin    hue shift in degrees over light to dark skin (minus = redder, plus = yellower/greener), and saturation factor"""
import sys, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import looks as L

GRAD = [((.25, .45, .80), (.80, .88, .96)), ((.10, .16, .30), (.95, .60, .35)), ((.30, .18, .12), (.95, .78, .66)), ((.05, .09, .05), (.45, .55, .25)), ((.02, .03, .06), (.30, .34, .42))]
SKIN = np.array([(.36, .22, .16), (.55, .37, .27), (.72, .52, .41), (.87, .69, .58)])

def check(fn):
    t = np.linspace(0, 1, 512)[:, None]; band = 0
    for a, b in GRAD:
        g = np.array(a) + (np.array(b) - np.array(a)) * t; o = fn(g[None])[0]
        band = max(band, float((np.abs(np.diff(o, axis=0)).max(1) / np.abs(np.diff(g, axis=0)).max(1)).max()))
    r = np.linspace(0, 1, 256); y = fn(np.repeat(r[None, :, None], 3, -1))[0] @ L.LUMA
    h0, s0, _ = L.rgb2hsv(SKIN); h1, s1, _ = L.rgb2hsv(fn(SKIN[None])[0]); dh = (h1 - h0 + 180) % 360 - 180
    return dict(band=round(band, 2), rev=int((np.diff(y) < -1e-3).sum()), crush=int((y < y[0] + 2 / 255).sum() - 1), lift=round(float(y[0]), 3), white=round(float(y[-1]), 3),
                skin=round(float(dh.mean()), 1), skin_sat=round(float((s1 / s0).mean()), 2))

if __name__ == '__main__':
    for f in sys.argv[1:]:
        lut = L.load_cube(f); r = check(lambda c: L.apply_cube(c, lut)); bad = [k for k, b in (('banding', r['band'] > 4), ('tone reversal', r['rev'] > 0), ('crushed', r['crush'] > 14), ('skin', abs(r['skin']) > 14)) if b]
        print(f"{Path(f).stem:28s} {r}  {'!! ' + ', '.join(bad) if bad else 'ok'}")
