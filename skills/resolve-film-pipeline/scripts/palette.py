#!/usr/bin/env python3
"""Feeling-first grade for one shot: tone -> palette by subtraction -> tapered tint -> light from its real direction.

  palette.py sheet SHOTS.json OUT.jpg [30,60,100]   rows = shots, columns = original + strengths
  palette.py light SHOTS.json OUT.jpg               original | grade without pools | with pools | where the pools are
  palette.py cube  SHOTS.json NAME OUT.cube [1.0]   colour part only (a LUT can't hold the light gradient: do that in fx.lua or a Power Window)

SHOTS.json: {name: {"file": still or .npy, "feeling": "...", ...}}. Every number is a starting point for the feeling, not a rule. All optional:
  gamma     >1 darker, <1 brighter. The mood decides            contrast  -.3 .. .6     white  where the brightest tones stop (1; .8 pulls a blank sky down)
  lead, partner   OKLab hues in degrees (skin 45-60, yellow 105, green 140, cyan 200, blue 255)     width  how wide each family is (35)
  keep, partner_keep, mute   chroma multipliers for lead / partner / everything else                mute_lum  lightness change of the muted colours
  cap       chroma ceiling (.2); raise it when the lead colour is meant to shout
  pull      0..1, how far neighbouring hues move toward lead / partner
  tint_hue, tint      tint strength in the highlights (.02 gentle, .05 bold); mids get .5 of it, shadows shadow_tint (.15) of it on the opposite hue
  glow      0..1: treat alpenglow / sunset light on its own (bright pinks to golds keep their hue spread and brightness) while the rest is graded
  glow_chroma  how strong that light is against the file (1.12 = as shot, 1.5 = nearer to what the eye saw; past 2 it goes flat and orange)     glow_turn  degrees toward rose (negative)
  bloom     [amount, size]: the glow spills into the air around it (.25, .03)
  wash      [hue, 0..1 how much, chroma .04-.13, 0..1 how much the lead colour survives]: drenches the frame in one colour family
  haze      [hue, amount at the top, amount at the bottom, lightness .4-.8, chroma]: coloured air in front of the picture (position-based, not in the LUT)
  light     [angle the light comes from (0 right, 90 top), stops darker on the far side, stops brighter on the near side]
  pools     fake light: [{"at": [x, y], "size": [rx, ry], "angle": 0, "ev": .4, "clarity": -.5, "air": .2, "warm": 0}, ...], y down. Wide soft falloff, never an object's outline.
            clarity < 0 softens local contrast; air = the opposite of dehaze, in the colour of the light already there; warm = OKLab shift (.02 = a little, < 0 cooler)
            sat multiplies colour; "only": "lights" or "shadows" limits the pool to that part of the tones (window + qualifier)
  subject   [cx, cy, rx, ry, stops] in 0..1, y down
Idea for the palette and taper steps: Jacob Wagler, The Cinematic Clarity System (stills, Lightroom), rebuilt in OKLab."""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import looks as L, looks2 as K
wrap = lambda d: (d + 180) % 360 - 180
smooth = L.smooth

def colour(c, p):
    x = np.clip(c, 0, 1) ** p.get('gamma', 1.)
    q0 = K.to_lab(c); q = K.to_lab(x); l = np.clip(q[..., 0], 0, 1); C = np.hypot(q[..., 1], q[..., 2]); h = np.degrees(np.arctan2(q[..., 2], q[..., 1])) % 360
    act = 1 - np.exp(-(C / .03) ** 2)                                         # near-neutrals have no real hue: leave them to the tint
    w = p.get('width', 35); wl = K.bump(h, p['lead'], w); wp = K.bump(h, p['partner'], w) if 'partner' in p else np.zeros_like(h)
    rest = np.clip(1 - wl - wp, 0, 1); mute = p.get('mute', .5)
    k = (wl * p.get('keep', 1.) + wp * p.get('partner_keep', .8) + rest * mute) / np.maximum(wl + wp + rest, 1e-6)
    dh = p.get('pull', .3) * act * (wl * wrap(p['lead'] - h) + (wp * wrap(p['partner'] - h) if 'partner' in p else 0))
    C = C * (1 + (k - 1) * act); cap = p.get('cap', .2); C = np.where(C > cap * .6, cap * .6 + cap * .4 * np.tanh((C - cap * .6) / (cap * .4)), C)
    l = np.clip(l + p.get('mute_lum', 0.) * rest * act, 0, 1); ct = p.get('contrast', 0.); l = np.clip(l + ct * (l - .5) * 2 * l * (1 - l), 0, 1) * np.cbrt(p.get('white', 1.) ** 2.4)
    H = np.radians(h + dh); a, b = C * np.cos(H), C * np.sin(H)
    t, th = p.get('tint', 0.), np.radians(p.get('tint_hue', p['lead'])); hi = smooth(.55, .95, l); sh = 1 - smooth(.15, .5, l); mid = 1 - hi - sh
    s = t * (hi + .5 * mid - p.get('shadow_tint', .15) * sh) * smooth(0., .12, l)      # pure black stays neutral
    a, b = a + s * np.cos(th), b + s * np.sin(th)
    if p.get('glow'):
        C0 = np.hypot(q0[..., 1], q0[..., 2]); h0 = np.degrees(np.arctan2(q0[..., 2], q0[..., 1])) % 360
        k = p['glow'] * smooth(.5, .75, q0[..., 0]) * K.bump(h0, 48, 48) * smooth(.008, .035, C0)
        gc = p.get('glow_chroma', 1.12); C1 = C0 * gc; C1 = np.where(C1 > .09, .09 + .06 * np.tanh((C1 - .09) / .06), C1); h1 = np.radians(h0 + p.get('glow_turn', 0) * smooth(20, 60, h0) * (h0 < 180))
        l = l + (np.minimum(q0[..., 0] * .97, .95) - .25 * np.clip(C1 - C0, 0, 1) - l) * k * .75; a = a + (C1 * np.cos(h1) - a) * k; b = b + (C1 * np.sin(h1) - b) * k
    if 'wash' in p:
        wh, am, ch, hold = p['wash']; wh = np.radians(wh); m = am * (1 - hold * wl * act); tc = ch * np.clip(np.sin(np.pi * np.clip(l, 0, 1) ** 1.3), 0, 1) ** .7
        a, b = a * (1 - m) + tc * np.cos(wh) * m, b * (1 - m) + tc * np.sin(wh) * m
    return K.fit(np.stack([l, a, b], -1))

def fast(im, p, n=41):
    """colour() through a 41-point LUT, as Resolve would apply it."""
    from scipy.ndimage import map_coordinates
    g = np.linspace(0, 1, n); G = colour(np.stack(np.meshgrid(g, g, g, indexing='ij'), -1).reshape(-1, 3), p).reshape(n, n, n, 3)
    at = np.moveaxis(np.clip(im, 0, 1), -1, 0) * (n - 1); return np.stack([map_coordinates(G[..., c], at, order=1) for c in range(3)], -1)

def pool_mask(shape, o):
    H, W = shape; y, x = np.mgrid[0:H, 0:W]; dx, dy = x / W - o['at'][0], (y / H - o['at'][1]) * H / W; t = np.radians(o.get('angle', 0)); rx, ry = o['size'][0], o['size'][1] * H / W
    return np.exp(-1.4 * (((dx * np.cos(t) - dy * np.sin(t)) / rx) ** 2 + ((dx * np.sin(t) + dy * np.cos(t)) / ry) ** 2))

def pools(c, p):
    from scipy.ndimage import gaussian_filter
    for o in p.get('pools', []):
        m = pool_mask(c.shape[:2], o)[..., None]; W = c.shape[1]
        if 'only' in o:
            t = smooth(.25, .6, gaussian_filter(c @ L.LUMA, W * .004))[..., None]; m = m * (t if o['only'] == 'lights' else 1 - t)
        if o.get('clarity'):
            y = c @ L.LUMA; d = .75 * (y - gaussian_filter(y, W * .025)) + .15 * (y - gaussian_filter(y, W * .004))      # mostly large-scale contrast: taking out the fine detail smears like Vaseline
            d = np.tanh(d / .12) * .12; c = np.clip(c + (o['clarity'] * d * 4 * y * (1 - y))[..., None] * m, 0, 1)
        if o.get('air'):
            y = c @ L.LUMA; w = m[..., 0] * np.clip(y, 0, 1) ** 2 + 1e-9; glow = (c * w[..., None]).sum((0, 1)) / w.sum(); c = c + (glow - c) * m * o['air']
        lin = np.clip(c, 0, 1) ** 2.4; g = 2. ** (o.get('ev', 0) * m); c = np.where(g > 1, lin * g / (1 + lin * (g - 1)), lin * g) ** (1 / 2.4)
        if 'sat' in o: y = (c @ L.LUMA)[..., None]; c = np.clip(y + (c - y) * (1 + (o['sat'] - 1) * m), 0, 1)
        if o.get('warm'): q = K.to_lab(c); k = o['warm'] * m[..., 0] * smooth(.1, .6, q[..., 0]); q[..., 1] += .35 * k; q[..., 2] += k; c = np.clip(K.to_rgb_lin(q), 0, 1) ** (1 / 2.4)
    return c

def light(c, p):
    H, W = c.shape[:2]; y, x = np.mgrid[0:H, 0:W]; x, y = x / (W - 1), y / (H - 1); ev = np.zeros((H, W))
    if 'haze' in p:
        hu, top, bot, hl, hc = p['haze']; hu = np.radians(hu); air = K.fit(np.array([[hl, hc * np.cos(hu), hc * np.sin(hu)]]))[0]
        c = c + (air - c) * (top + (bot - top) * smooth(0, 1, y))[..., None]
    if 'light' in p:
        ang, far, near = p['light']; r = np.radians(ang); d = (x - .5) * np.cos(r) - (y - .5) * np.sin(r); d /= np.abs(d).max()
        ev += near * smooth(0, 1, d) - far * smooth(0, 1, -d)
    if 'bloom' in p:
        from scipy.ndimage import gaussian_filter
        am, sz = p['bloom']; q = K.to_lab(c); h = np.degrees(np.arctan2(q[..., 2], q[..., 1])) % 360
        k = (smooth(.55, .8, q[..., 0]) * K.bump(h, 48, 45) * smooth(.03, .08, np.hypot(q[..., 1], q[..., 2])))[..., None]; lin = np.clip(c, 0, 1) ** 2.4 * k
        sp = am * (.85 * np.stack([gaussian_filter(lin[..., i], sz * W) for i in range(3)], -1) + .15 * np.stack([gaussian_filter(lin[..., i], sz * W * 2) for i in range(3)], -1))
        sp = sp * (.25 + .75 * smooth(.08, .35, c @ L.LUMA))[..., None]      # deep shadow takes little of it, else black forest turns brown
        c = (1 - (1 - np.clip(c, 0, 1) ** 2.4) * (1 - np.clip(sp, 0, 1))) ** (1 / 2.4)
    if 'subject' in p:
        cx, cy, rx, ry, st = p['subject']; ev += st * (1 - smooth(.5, 1.3, np.hypot((x - cx) / rx, (y - cy) / ry)))
    lin = np.clip(c, 0, 1) ** 2.4; g = 2 ** ev[..., None]
    return pools(np.where(g > 1, lin * g / (1 + lin * (g - 1)), lin * g) ** (1 / 2.4), p)          # brightening rolls off, never clips

def grade(c, p, s=1.): return c * (1 - s) + light(fast(c, p), p) * s

def subject_check(src, out, p):
    """Flag a subject that was darker than its surroundings and ended up brighter: that's when a mask starts to show."""
    if 'subject' not in p: return ''
    H, W = src.shape[:2]; y, x = np.mgrid[0:H, 0:W]; cx, cy, rx, ry, _ = p['subject']; r = np.hypot((x / W - cx) / rx, (y / H - cy) / ry)
    m = lambda im, k: np.median((im @ L.LUMA)[k]); i, o = r < .8, (r > 1.3) & (r < 2.2)
    return 'SUBJECT NOW BRIGHTER THAN SURROUNDINGS' if m(src, i) < m(src, o) and m(out, i) > m(out, o) else 'subject ok'

def load(f, w=960):
    from PIL import Image
    if f.endswith('.npy'): return np.load(f) / 65535.
    im = Image.open(f).convert('RGB'); return np.asarray(im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)) / 255.

def sheet(shots, out, strengths):
    from PIL import Image, ImageDraw, ImageFont
    W, H, T = 800, 450, 44; big, small = ImageFont.load_default(26), ImageFont.load_default(20)
    S = Image.new('RGB', (W * (len(strengths) + 1), (H + T) * len(shots)), (18, 18, 18)); d = ImageDraw.Draw(S); rng = np.random.default_rng(0)
    for r, (n, p) in enumerate(shots.items()):
        src = load(p['file']); full = grade(src, p); ims = [src] + [src * (1 - s) + full * s for s in strengths]
        for c, im in enumerate(ims):
            t = Image.fromarray(np.clip(im * 255 + rng.random(im.shape), 0, 255).astype(np.uint8)); t.thumbnail((W, H), Image.LANCZOS)
            S.paste(t, (c * W + (W - t.width) // 2, r * (H + T) + T)); med = np.median(im @ L.LUMA)
            d.text((c * W + 10, r * (H + T) + 8), f'{r + 1}  {n}: {p["feeling"]}' if c == 0 else f'{strengths[c - 1]:.0%}', font=big if c else small, fill=(235, 230, 215))
        y = [im @ L.LUMA for im in (src, full)]
        print(n, 'median %.2f -> %.2f' % tuple(np.median(v) for v in y), '| below .02: %.0f%% -> %.0f%%' % tuple(100 * (v < .02).mean() for v in y), '|', subject_check(src, full, p))
    S.save(out, quality=93)

def light_sheet(shots, out):
    from PIL import Image, ImageDraw, ImageFont
    W, H, T = 800, 450, 44; F = ImageFont.load_default(20); S = Image.new('RGB', (W * 4, (H + T) * len(shots)), (18, 18, 18)); d = ImageDraw.Draw(S); rng = np.random.default_rng(0)
    for r, (n, p) in enumerate(shots.items()):
        im = load(p['file']); s = p.get('strength', 1.); a = im * (1 - s) + light(fast(im, p), {**p, 'pools': []}) * s; b = pools(a, p); mp = np.repeat((a @ L.LUMA)[..., None], 3, -1) * .45
        for o in p['pools']: mp = mp + pool_mask(im.shape[:2], o)[..., None] * np.array([1, .75, .3] if o.get('ev', 0) >= 0 else [.2, .4, 1]) * .45
        for c, (v, t) in enumerate([(im, f'{r + 1}  {n}: {p["feeling"]}'), (a, f'grade, no light ({s:.0%})'), (b, 'with light'), (mp, 'where: orange lifts, blue darkens')]):
            i = Image.fromarray(np.clip(v * 255 + rng.random(v.shape), 0, 255).astype(np.uint8)); i.thumbnail((W, H), Image.LANCZOS); S.paste(i, (c * W, r * (H + T) + T)); d.text((c * W + 10, r * (H + T) + 10), t, font=F, fill=(235, 230, 215))
    S.save(out, quality=93)

if __name__ == '__main__':
    cmd, js, *a = sys.argv[1:]; shots = json.loads(Path(js).read_text())
    if cmd == 'sheet': sheet(shots, a[0], [float(v) / 100 for v in (a[1] if len(a) > 1 else '30,60,100').split(',')])
    elif cmd == 'light': light_sheet(shots, a[0])
    else:
        g = np.linspace(0, 1, 33); b, gg, r = np.meshgrid(g, g, g, indexing='ij'); q = np.stack([r, gg, b], -1).reshape(-1, 3); s = float(a[2]) if len(a) > 2 else 1.
        with open(a[1], 'w') as f: f.write('LUT_3D_SIZE 33\n'); np.savetxt(f, np.clip(q * (1 - s) + colour(q, shots[a[0]]) * s, 0, 1), '%.6f')
