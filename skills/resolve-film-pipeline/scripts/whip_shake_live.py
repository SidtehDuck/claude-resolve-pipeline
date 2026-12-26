#!/usr/bin/env python3
"""Whip Shake as plain, editable Fusion nodes with normal keyframes, for a 30-frame Fusion clip of two overlapping shots.

  whip_shake_live.py IN.comp OUT.comp [Left|Right|Up|Down]
IN.comp = ExportFusionComp of the Fusion clip (MediaIn1 = outgoing, MediaIn2 = incoming). Steps: references/transitions.md.
"""
import re, sys
from whip_shake import DIRS, SHAKE, GLOW, GLOW_BLEND, GLOW_SIZE, BLUR_QUALITY, val

def keys(name, *ks):   # (frame, value, LH, RH), handles in frames; None = straight
    rows = ', '.join(f'[{f}] = {{ {v}' + ''.join(f', {n} = {{ {h[0]}, {h[1]} }}' for n, h in (('LH', l), ('RH', r)) if h) + ' }' for f, v, l, r in ks)
    return f'{name} = BezierSpline {{ SplineColor = {{ Red = 225, Green = 180, Blue = 60 }}, NameSet = true, KeyFrames = {{ {rows} }}, }},'
def link(inp, op, out='Output'): return f'{inp} = Input {{ SourceOp = "{op}", Source = "{out}", }},'
def pos(x, y): return f'ViewInfo = OperatorInfo {{ Pos = {{ {x}, {y} }} }},'

def tools(d):
    angle, dist, flip = DIRS[d]
    ease = lambda name, v: keys(name, (11, 0, None, (15.55, 0)), (18, v, (13.45, v), None))      # ease in/out cubic
    blur = val(MotionBlur=1, Quality=BLUR_QUALITY, ShutterAngle=180, Edges=3)
    return '\n'.join([
        ease('SlideDistance', dist), ease('CrossfadeMix', 1),
        keys('ShakeStrength', (0, 0, None, (14, 0)), (15, 1, (13, 1), (17, 1)), (29, 0, (16, 0), None)),
        keys('GlowAmount', (13, 0, None, (13.67, GLOW/3)), (15, GLOW, (14.33, GLOW*2/3), (15.67, GLOW*2/3)), (17, 0, (16.33, GLOW/3), None)),
        f'SlidePath = Vector {{ Inputs = {{ {link("Distance", "SlideDistance", "Value")} {val(Angle=angle, ImageAspect=16/9)} }}, }},',
        f'SlideOut = Transform {{ NameSet = true, Inputs = {{ {link("Input", "MediaIn1")} {link("Center", "SlidePath", "Position")} {blur} }}, {pos(220, 16.5)} }},',
        f'SlideIn = Transform {{ NameSet = true, Inputs = {{ {link("Input", "MediaIn2")} {link("Center", "SlidePath", "Position")} {blur} {val(**{flip: 1})} }}, {pos(220, 115.5)} }},',
        f'Crossfade = Dissolve {{ Transitions = {{ [0] = "DFTDissolve" }}, NameSet = true, Inputs = {{ {link("Mix", "CrossfadeMix", "Value")} {link("Background", "SlideOut")} {link("Foreground", "SlideIn")} }}, {pos(330, 66)} }},',
        f'CamShake = CameraShake {{ NameSet = true, Inputs = {{ {link("Input", "Crossfade")} {val(**SHAKE)} {link("OverallStrength", "ShakeStrength", "Value")} }}, {pos(440, 66)} }},',
        f'GlowPop = Glow {{ NameSet = true, Inputs = {{ {link("Input", "CamShake")} Filter = Input {{ Value = FuID {{ "Fast Gaussian" }}, }}, {val(XGlowSize=GLOW_SIZE, Blend=GLOW_BLEND)} {link("Glow", "GlowAmount", "Value")} }}, {pos(550, 66)} }},'])

if __name__ == '__main__':
    src, out, d = sys.argv[1], sys.argv[2], (sys.argv[3:] or ['Left'])[0]
    b = open(src).read()
    assert 'MediaIn2 = ' in b, 'need a Fusion clip made from two stacked shots'
    m = re.search(r'\n\tTools = (ordered\(\) )?\{', b); b = b[:m.end()] + '\n' + tools(d) + b[m.end():]
    m = re.search(r'\n\t\tMediaOut1 = \w+ \{.*?SourceOp = "\w+",\s*Source = "\w+"', b, re.S)
    b = b.replace(m.group(0), re.sub(r'SourceOp = "\w+"(,\s*Source = )"\w+"$', r'SourceOp = "GlowPop"\1"Output"', m.group(0)))
    open(out, 'w').write(b)
