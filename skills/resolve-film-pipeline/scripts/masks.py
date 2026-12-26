#!/usr/bin/env python3
"""Selective grading on stills, to try an idea before building it in Resolve.

  masks.py sheet SHOTS.json OUT.jpg     original | "before" grade if given, else 60 % | selective | the masks, coloured

A shot = {"file", "feeling", "masks": {name: spec}, "layers": [layer, ...], "before": optional whole-frame palette.py settings to compare with}
Mask spec, one of:
  {"points": [[x,y],..], "not": [[x,y],..]}   click on a thing (0..1, y down). SAM 2.1.             Resolve: Magic Mask (Studio) or a drawn, tracked window
  {"depth": [a, b]}                            0 = nearest, 1 = farthest, ramps from a to b.          Resolve: Depth Map (Studio)
  {"hue": [centre, width], "chroma": min}      OKLab hue                                              Resolve: Qualifier
  {"luma": [a, b]}                             ramps up from a to b                                   Resolve: Qualifier, luminance only
  {"ellipse": [cx, cy, rx, ry, soft]}          Resolve: Power Window
  {"any": [spec, spec]}                        several things in one mask (click each one separately: one click set finds one thing)
  plus "soft": feather in frame widths (.003)
Layer = {"mask": "a", "a & b", "!a", "a & !b" or "all", "amount": 0..1, "ev": stops, any palette.py setting}. Layers run in order, like nodes.
Models: $HF_HOME (default ~/.cache/huggingface, downloaded on first use), run on the CPU; masks are cached next to SHOTS.json. Single frames only: nothing here tracks a moving shot."""
import hashlib, json, os, sys, time
os.environ.setdefault('OMP_NUM_THREADS', '4')
from pathlib import Path
import numpy as np
os.environ.setdefault('HF_HOME', os.path.expanduser('~/.cache/huggingface'))
sys.path.insert(0, str(Path(__file__).parent))
import looks as L, looks2 as K, palette as P
from scipy.ndimage import gaussian_filter, map_coordinates, uniform_filter
_m = {}

def colour(im, p, n=41):
    """palette.colour through a 41-point LUT, as Resolve would apply it: ten times faster than per pixel."""
    g = np.linspace(0, 1, n); G = P.colour(np.stack(np.meshgrid(g, g, g, indexing='ij'), -1).reshape(-1, 3), p).reshape(n, n, n, 3)
    at = np.moveaxis(np.clip(im, 0, 1), -1, 0) * (n - 1); return np.stack([map_coordinates(G[..., c], at, order=1) for c in range(3)], -1)

def sam(im, pts, neg):
    import torch; from transformers import Sam2Model, Sam2Processor
    if 'sam' not in _m: n = 'facebook/sam2.1-hiera-small'; _m['sam'] = Sam2Processor.from_pretrained(n), Sam2Model.from_pretrained(n).eval()
    pr, mo = _m['sam']; H, W = im.shape[:2]; xy = [[x * W, y * H] for x, y in pts + neg]
    i = pr(images=(im * 255).astype(np.uint8), input_points=[[xy]], input_labels=[[[1] * len(pts) + [0] * len(neg)]], return_tensors='pt')
    with torch.no_grad():
        k = hash(im.tobytes()); v = i.pop('pixel_values')
        if _m.get('key') != k: _m['key'], _m['emb'] = k, mo.get_image_embeddings(v)     # one slow pass per picture, clicks are nearly free
        o = mo(**i, image_embeddings=_m['emb'], multimask_output=False)
    return (pr.post_process_masks(o.pred_masks, i['original_sizes'])[0][0, 0].numpy() > 0).astype(float)

def depth(im):
    import torch; from transformers import AutoImageProcessor, AutoModelForDepthEstimation as D
    if 'dep' not in _m: n = 'depth-anything/Depth-Anything-V2-Small-hf'; _m['dep'] = AutoImageProcessor.from_pretrained(n), D.from_pretrained(n).eval()
    pr, mo = _m['dep']
    with torch.no_grad(): d = mo(**pr(images=(im * 255).astype(np.uint8), return_tensors='pt')).predicted_depth[None]
    d = torch.nn.functional.interpolate(d, im.shape[:2], mode='bicubic')[0, 0].numpy(); a, b = np.percentile(d, [1, 99]); return 1 - np.clip((d - a) / (b - a), 0, 1)

def snap(m, y, r):
    """Guided filter: pull the mask edge onto the picture's own edges, so hair and spokes don't get a halo."""
    f = lambda v: uniform_filter(v, 2 * r + 1); my, mm = f(y), f(m); a = (f(y * m) - my * mm) / (f(y * y) - my ** 2 + 1e-3); return np.clip(f(a) * y + f(mm - a * my), 0, 1)

def build(im, spec, cache):
    if 'any' in spec: return np.max([build(im, x, cache) for x in spec['any']], 0)
    k = cache / (hashlib.md5(im.tobytes() + json.dumps([spec.get(x) for x in ('points', 'not')] if 'points' in spec else 'depth').encode()).hexdigest()[:12] + '.npy')
    if 'points' in spec or 'depth' in spec:
        if not k.exists(): np.save(k, sam(im, spec['points'], spec.get('not', [])) if 'points' in spec else depth(im))
        m = np.load(k)
        m = snap(m, im @ L.LUMA, 4) if 'points' in spec else P.smooth(*spec['depth'], snap(m, im @ L.LUMA, 8))
    elif 'hue' in spec:
        q = K.to_lab(im); h = np.degrees(np.arctan2(q[..., 2], q[..., 1])) % 360; c = spec.get('chroma', .04); m = K.bump(h, *spec['hue']) * P.smooth(c * .6, c * 1.4, np.hypot(q[..., 1], q[..., 2]))
    elif 'luma' in spec: m = P.smooth(*spec['luma'], im @ L.LUMA)
    else: cx, cy, rx, ry, s = spec['ellipse']; H, W = im.shape[:2]; y, x = np.mgrid[0:H, 0:W]; m = 1 - P.smooth(1 - s, 1 + s, np.hypot((x / W - cx) / rx, (y / H - cy) / ry))
    return gaussian_filter(m, spec.get('soft', .0015) * im.shape[1])

def aerial(c, d, start=.2, haze=.35, sat=.6, soft=.5, dark=.0, curve=2., air=None, keep=None):
    """Distance: the farther away, the paler, softer and less saturated. c graded picture, d depth 0 near .. 1 far (masks spec {"depth": [0, 1]}).
    curve > 1 saves the haze for the far layers; dark = stops off the nearest things; air = haze colour (default: taken from the far, bright part of the picture); keep = mask to leave alone."""
    t = P.smooth(start, 1., d) ** curve; W = c.shape[1]
    if keep is not None: t = t * (1 - keep)
    y = c @ L.LUMA
    if air is None: w = d ** 6 * np.clip(y, 0, 1); air = (c * w[..., None]).sum((0, 1)) / w.sum()
    lo = gaussian_filter(y, W * .02); c = c - ((y - lo) * soft * t)[..., None] * .7
    y = (c @ L.LUMA)[..., None]; c = y + (c - y) * (1 - (1 - sat) * t[..., None])
    c = c + (np.asarray(air) - c) * (haze * t * (1 - P.smooth(.55, .95, y[..., 0])))[..., None]             # haze fills the darks of far things and leaves sky and snow bright
    return np.clip(np.clip(c, 0, 1) * 2 ** (-dark * (1 - P.smooth(0., .5, d)) / 2.4)[..., None], 0, 1)

def spread(d, skip=None, mix=.8):
    """Depth maps squeeze everything behind a close subject into one value, and haze on that is a flat curtain. This ranks the background's own depths, so fields, slopes, peaks and sky become separate steps."""
    ok = np.ones(d.shape, bool) if skip is None else skip < .1; v = np.sort(d[ok][::7]); r = np.searchsorted(v, d.ravel()).reshape(d.shape) / len(v)
    return gaussian_filter(d * (1 - mix) + r * mix, d.shape[1] * .003) if skip is None else np.where(skip > .5, d, gaussian_filter(d * (1 - mix) + r * mix, d.shape[1] * .003))

def even_light(c, a=.35, r=.03):
    """Harsh sun: pull big bright and dark areas toward each other, keep the detail inside them. Edge-aware, so no halos. In Resolve: Highlights down / Shadows up plus windows."""
    q = K.to_lab(c); y = q[..., 0]; R = max(int(c.shape[1] * r), 2); f = lambda v: uniform_filter(v, 2 * R + 1); my = f(y); var = f(y * y) - my ** 2; k = var / (var + .004); base = f(k) * y + f(my * (1 - k))
    n = np.clip(y - a * (base - np.median(base)) * np.where(base > np.median(base), 1., .8), 0, 1); q[..., 1:] *= np.clip(n / np.maximum(y, .05), .7, 1.25)[..., None]; q[..., 0] = n; return K.fit(q)

def skin_mask(im, spec, cache):
    """Clicked faces and hands, limited to skin hues so beard, glasses and cloth stay with the scene."""
    q = K.to_lab(im); h = np.degrees(np.arctan2(q[..., 2], q[..., 1])) % 360; k = K.bump(h, 52, 30) * P.smooth(.012, .03, np.hypot(q[..., 1], q[..., 2]))
    return gaussian_filter(build(im, spec, cache) * k, im.shape[1] * .0025)

def skin(src, g, m, own=.75, sat=.95, light=.35):
    """Skin follows the scene's light and keeps its own colour: own = how much of its real hue and strength stays, the rest is the grade. Never lighter than it was shot."""
    a, b = K.to_lab(src), K.to_lab(g); L_ = np.minimum(b[..., 0] * (1 - light) + a[..., 0] * light, np.maximum(a[..., 0], b[..., 0] * .98)); rel = np.clip(L_ / np.maximum(a[..., 0], .05), .6, 1.1)[..., None]
    out = K.fit(np.concatenate([L_[..., None], a[..., 1:] * sat * rel * own + b[..., 1:] * (1 - own)], -1)); return g * (1 - m[..., None]) + out * m[..., None]

def night_clean(c, a=.8, size=.006):
    """Night noise: smooth the colour everywhere it is dark, and a little of the grain. Do it before lifting anything."""
    q = K.to_lab(c); W = c.shape[1]; w = a * (1 - P.smooth(.25, .6, gaussian_filter(q[..., 0], W * .004)))
    for i in (1, 2): q[..., i] += (gaussian_filter(q[..., i], W * size) - q[..., i]) * w
    q[..., 0] += (gaussian_filter(q[..., 0], W * .0011) - q[..., 0]) * w * .7; return K.fit(q)

def lamps(c, amount=.5, size=.012, wide=.3, floor=.7):
    """Lamps, headlights, moon: light of any colour spills into the dark around it. amount near the lamp, wide = share of a much larger, fainter glow."""
    lin = np.clip(c, 0, 1) ** 2.4; k = P.smooth(floor, .97, c.max(-1))[..., None] * lin; W = c.shape[1]; b = lambda z: np.stack([gaussian_filter(k[..., i], z * W) for i in range(3)], -1)
    near = P.smooth(0., .10, gaussian_filter(c @ L.LUMA, W * .01))[..., None]                 # solid black takes almost no glow, or it reads as fog
    return (1 - (1 - lin) * (1 - np.clip(amount * (.15 + .85 * near) * ((1 - wide) * b(size) * 1.6 + wide * b(size * 5) * 2.5), 0, .95))) ** (1 / 2.4)

def soften(c, a=.5):
    """Undo phone sharpening: a = how much of the finest detail goes."""
    return c + (np.stack([gaussian_filter(c[..., i], c.shape[1] * .0011) for i in range(3)], -1) - c) * a

def pick(expr, M, shape):
    out = np.ones(shape)
    for t in expr.split('&'): t = t.strip(); out = out * (1. if t == 'all' else 1 - M[t[1:]] if t[0] == '!' else M[t])
    return out

def run(im, p, cache):
    M = {n: build(im, s, cache) for n, s in p['masks'].items()}; out = im
    for l in p['layers']:
        g = P.light(colour(out, {'lead': 60, 'mute': 1., 'pull': 0., 'cap': .3, **l}), l)
        if 'ev' in l: v = np.clip(g, 0, 1) ** 2.4; e = 2. ** l['ev']; g = (v * e / (1 + v * max(e - 1, 0))) ** (1 / 2.4)
        m = (pick(l['mask'], M, im.shape[:2]) * l.get('amount', 1.))[..., None]; out = out * (1 - m) + g * m
    return out, M

if __name__ == '__main__':
    from PIL import Image, ImageDraw, ImageFont
    js = Path(sys.argv[2]); S = json.loads(js.read_text()); cache = js.parent / 'mask_cache'; cache.mkdir(exist_ok=True); W, H, T = 800, 450, 44
    C = [(1, .35, .2), (.2, .7, 1), (.4, 1, .3), (1, .85, .2), (.8, .4, 1)]; F = ImageFont.load_default(20); sh = Image.new('RGB', (W * 4, (H + T) * len(S)), (18, 18, 18)); d = ImageDraw.Draw(sh); rng = np.random.default_rng(0)
    for r, (n, p) in enumerate(S.items()):
        t0 = time.time(); im = P.load(p['file']); out, M = run(im, p, cache); ov = np.repeat((im @ L.LUMA)[..., None], 3, -1) * .5
        for c, m in zip(C, M.values()): ov = ov + m[..., None] * np.array(c) * .4
        print(n, {k: f'{v.mean():.0%}' for k, v in M.items()}, 'median %.2f -> %.2f' % tuple(np.median(v @ L.LUMA) for v in (im, out)), f'{time.time() - t0:.0f}s', flush=True)
        for c, (v, t) in enumerate([(im, f'{r + 1}  {n}: {p["feeling"]}'), (P.light(colour(im, p['before']), p['before']) if 'before' in p else im * .4 + out * .6, 'whole-frame grade (last time)' if 'before' in p else '60%'), (out, 'selective' if 'before' in p else '100%'), (ov, 'masks: ' + ', '.join(M))]):
            i = Image.fromarray(np.clip(v * 255 + rng.random(v.shape), 0, 255).astype(np.uint8)); i.thumbnail((W, H), Image.LANCZOS); sh.paste(i, (c * W, r * (H + T) + T)); d.text((c * W + 10, r * (H + T) + 10), t, font=F, fill=(235, 230, 215))
    sh.save(sys.argv[3], quality=93)
