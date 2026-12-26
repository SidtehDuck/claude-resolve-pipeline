#!/usr/bin/env python3
"""Whip Shake: mirrored slide + camera shake + glow pop, as Resolve Edit-page templates.

  whip_shake.py [--install]     write fusion/*.setting (and copy into Resolve's user templates; restart Resolve)

Makes 4 transitions "Whip Shake Left/Right/Up/Down" (30 f, needs 15 f handles each side) and one effect
"Whip Shake FX" (shake + glow only: 30 f adjustment clip centred on a cut that has a stock 8 f Slide).
Numbers from the tutorial instagram.com/p/DfoYcCDgGQM (jcksn.brela), read off the screen. See references/transitions.md.
"""
import pathlib, shutil, sys

LEN, SLIDE = 30, 8                     # whole move / slide part, frames at 24 fps, both centred on the cut
SHAKE = dict(XDeviation=0, YDeviation=0.2, RotationDeviation=0.3, Randomness=0.5, Speed=0.5, Edges=3)  # 3 = Mirror
GLOW, GLOW_BLEND, GLOW_SIZE, GLOW_HALF = 0.5, 0.07, 10, 2
BLUR_QUALITY = 16                      # tutorial uses 4-5; that shows stepped ghosts on dark subjects
N = LEN - 1                            # Resolve runs 0..1 over frames 0..29, so frame f sits at f/29
PEAK = LEN // 2 / N                    # frame 15 = first frame of the new shot
DIRS = dict(Left=(-180, 1, 'FlipHoriz'), Right=(0, 1, 'FlipHoriz'), Up=(90, .5625, 'FlipVert'), Down=(-90, .5625, 'FlipVert'))

def spline(name, keys):
    """keys: [(x, y, LH or None, RH or None)], x normalised 0..1 over the clip/transition"""
    rows = []
    for x, y, lh, rh in keys:
        p = [f'{y:.6f}'] + [f'{n} = {{ {h[0]:.6f}, {h[1]:.6f} }}' for n, h in (('LH', lh), ('RH', rh)) if h]
        rows.append(f'[{x:.6f}] = {{ {", ".join(p)} }}')
    return (f'{name}Lookup = LUTBezier {{ KeyColorSplines = {{ [0] = {{ {", ".join(rows)} }} }}, '
            'SplineColor = { Red = 255, Green = 255, Blue = 255 }, },')

def curve(name, keys, source, scale=1):
    return (f'{name} = LUTLookup {{ Inputs = {{ Source = Input {{ Value = FuID {{ "{source}" }}, }}, '
            f'Curve = Input {{ Value = FuID {{ "Custom" }}, }}, Scale = Input {{ Value = {scale}, }}, '
            f'Lookup = Input {{ SourceOp = "{name}Lookup", Source = "Value", }}, }}, }},\n' + spline(name, keys))

def line(pts):
    """straight segments, handles at thirds"""
    out = []
    for i, (x, y) in enumerate(pts):
        l = pts[i-1] if i else None; r = pts[i+1] if i + 1 < len(pts) else None
        out.append((x, y, l and (x + (l[0]-x)/3, y + (l[1]-y)/3), r and (x + (r[0]-x)/3, y + (r[1]-y)/3)))
    return out

def slide_keys():
    a, w = (LEN - SLIDE)/2/N, (SLIDE - 1)/N  # exact cubic ease in/out, squeezed into the middle SLIDE frames
    at = lambda u: a + u*w
    return [(0, 0, None, (a/3, 0)), (at(0), 0, (a*2/3, 0), (at(1/6), 0)), (.5, .5, (at(1/3), 0), (at(2/3), 1)),
            (at(1), 1, (at(5/6), 1), (at(1) + a/3, 1)), (1, 1, (1 - a/3, 1), None)]

def shake_keys():                            # handles as dragged in the video: slow start, sharp peak
    f = lambda n: n/29
    return [(0, 0, None, (f(14), 0)), (PEAK, 1, (f(13), 1), (f(17), 1)), (1, 0, (f(16), 0), None)]

def glow_keys():
    h = GLOW_HALF/N
    return line([(0, 0), (PEAK-h, 0), (PEAK, 1), (PEAK+h, 0), (1, 0)])

def val(**k): return ' '.join(f'{n} = Input {{ Value = {v}, }},' for n, v in k.items())
def pub(i, op, src, name=None, default=None, extra=''):
    return (f'Input{i} = InstanceInput {{ SourceOp = "{op}", Source = "{src}", '
            + (f'Name = "{name}", ' if name else '') + (f'Default = {default}, ' if default is not None else '') + extra + '},')

def shake_glow(source, feed):
    inp = f'Input = Input {{ SourceOp = "{feed}", Source = "Output", }},' if feed else ''
    return f'''
{curve("ShakeAmount", shake_keys(), source)}
{curve("GlowAmount", glow_keys(), source, GLOW)}
Shake = CameraShake {{ NameSet = true, Inputs = {{ {val(**SHAKE)}
  OverallStrength = Input {{ SourceOp = "ShakeAmount", Source = "Value", }}, {inp} }}, ViewInfo = OperatorInfo {{ Pos = {{ 220, 0 }} }}, }},
GlowPop = Glow {{ NameSet = true, Inputs = {{ Filter = Input {{ Value = FuID {{ "Fast Gaussian" }}, }}, {val(XGlowSize=GLOW_SIZE, Blend=GLOW_BLEND)}
  Glow = Input {{ SourceOp = "GlowAmount", Source = "Value", }}, Input = Input {{ SourceOp = "Shake", Source = "Output", }}, }}, ViewInfo = OperatorInfo {{ Pos = {{ 330, 0 }} }}, }},'''

FX_PUB = [pub(1, 'ShakeAmount', 'Scale', 'Shake Strength', 1), pub(2, 'Shake', 'YDeviation', 'Shake Vertical', SHAKE['YDeviation']),
          pub(3, 'Shake', 'RotationDeviation', 'Shake Rotation', SHAKE['RotationDeviation']), pub(4, 'Shake', 'Speed', 'Shake Speed', SHAKE['Speed']),
          pub(5, 'Shake', 'Randomness', 'Shake Randomness', SHAKE['Randomness']),
          pub(6, 'GlowAmount', 'Scale', 'Glow', GLOW), pub(7, 'GlowPop', 'Blend', 'Glow Blend', GLOW_BLEND)]

def group(op, mains, pubs, tools):
    return f'''{{
Tools = ordered() {{
{op} = GroupOperator {{
Inputs = ordered() {{
{mains}
{chr(10).join(pubs)}
}},
Outputs = {{ MainOutput1 = InstanceOutput {{ SourceOp = "GlowPop", Source = "Output", }}, }},
ViewInfo = GroupInfo {{ Pos = {{ 0, 0 }} }},
Tools = ordered() {{
{tools}
}},
}},
}},
ActiveTool = "{op}"
}}
'''

def transition(d):
    angle, scale, flip = DIRS[d]
    # distance is in frame widths, so vertical moves scale the curve by 9/16 (Vector has no Scale input)
    tools = f'''{curve("Slide", slide_keys(), "Transition")}
{curve("Travel", slide_keys(), "Transition", scale)}
Move = Vector {{ Inputs = {{ Distance = Input {{ SourceOp = "Travel", Source = "Value", }}, {val(Angle=angle, ImageAspect=16/9)} }}, }},
Outgoing = Transform {{ NameSet = true, Inputs = {{ {val(Edges=3, MotionBlur=1, Quality=BLUR_QUALITY, ShutterAngle=180)}
  Center = Input {{ SourceOp = "Move", Source = "Position", }}, }}, ViewInfo = OperatorInfo {{ Pos = {{ 0, 0 }} }}, }},
Incoming = Transform {{ NameSet = true, Inputs = {{ {val(Edges=3, **{flip: 1})}
  MotionBlur = Input {{ Expression = "Outgoing.MotionBlur", }}, Quality = Input {{ Value = {BLUR_QUALITY}, Expression = "Outgoing.Quality", }},
  ShutterAngle = Input {{ Value = 180, Expression = "Outgoing.ShutterAngle", }},
  Center = Input {{ SourceOp = "Move", Source = "Position", }}, }}, ViewInfo = OperatorInfo {{ Pos = {{ 0, 66 }} }}, }},
Mix = Dissolve {{ Transitions = {{ [0] = "DFTDissolve" }}, NameSet = true, Inputs = {{ Mix = Input {{ SourceOp = "Slide", Source = "Value", }},
  Background = Input {{ SourceOp = "Outgoing", Source = "Output", }}, Foreground = Input {{ SourceOp = "Incoming", Source = "Output", }}, }}, ViewInfo = OperatorInfo {{ Pos = {{ 110, 0 }} }}, }},
{shake_glow("Transition", "Mix")}'''
    pubs = FX_PUB + [pub(8, 'Outgoing', 'MotionBlur', None, 1), pub(9, 'Outgoing', 'Quality', 'Blur Quality', BLUR_QUALITY), pub(10, 'Outgoing', 'ShutterAngle', None, 180)]
    mains = '\n'.join(f'MainInput{i} = InstanceInput {{ SourceOp = "{o}", Source = "Input", }},' for i, o in ((1, 'Outgoing'), (2, 'Incoming')))
    return group(f'WhipShake{d}', mains, pubs, tools)

if __name__ == '__main__':
    out = pathlib.Path(__file__).resolve().parent.parent / 'fusion'
    files = {out/'Transitions'/f'Whip Shake {d}.setting': transition(d) for d in DIRS}
    files[out/'Effects'/'Whip Shake FX.setting'] = group('WhipShakeFX', 'MainInput1 = InstanceInput { SourceOp = "Shake", Source = "Input", },', FX_PUB, shake_glow('Duration', None))
    for p, text in files.items():
        p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text); print(p)
        if '--install' in sys.argv:
            q = pathlib.Path.home()/'.local/share/DaVinciResolve/Fusion/Templates/Edit'/p.parent.name/p.name
            q.parent.mkdir(parents=True, exist_ok=True); shutil.copy(p, q); print('  ->', q)
