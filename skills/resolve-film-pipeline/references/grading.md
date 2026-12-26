# Grading phone footage in Resolve Free (API-driven)
Decide what each scene should feel like first; this file is how to do it in Resolve.

## Node layout (the same on every clip, so CopyGrades works)
| node | label | content |
|---|---|---|
| 01 | Balance | per-clip CDL from `balance.py` (exposure toward a common mid, a gentle grey-world WB that only pulls casts part of the way, a common black floor) |
| 02 | Look | baked look LUT (`looks.py cube`), e.g. Atmos3 / Atmos2 / Silver / Ember, or a bespoke opener LUT |
| 03 | Lift | CDL shadow lift: Power 0.86-0.96, Offset 0.004 0.004 0.006 (opens the deep shadows without milking the blacks) |
| 04-06 | optional looks | other LUTs on disabled nodes, switched with `SetNodeEnabled` |
| last node | cohesion layer | one warm LUT on every clip with the **Key Output Gain at ~0.25-0.4, set by hand** (the API can't set it) |
Fusion page (before Color): masked locals, halation, finishing vignette.

Build it this way: the user adds the nodes on clip 1 in the UI, `CopyGrades` to all clips, re-apply each clip's CDLs, `SetLUT`, label the nodes. Some clips end up with extra nodes (one had 7): always read `GetNumNodes()` and the node labels before writing.

## Process that worked
1. **Balance first**, numerically (`balance.py`). Phone clips vary wildly. Bring them to a common mid and black floor before any look.
2. **Look exploration on stills, not in Resolve:** `looks.py sheet OUT.png clips looks` renders a labelled grid (rows = clips, columns = looks). the user picks a base and flags shots. Bake the winner with `looks.py cube NAME OUT.cube`, copy it to `/opt/resolve/LUT/<Film>/`, `RefreshLUTList`, `SetLUT`.
3. **Per-clip exceptions** as a second LUT variant (e.g. "silver" for overcast shots, "ember" for warm action, a bespoke opener) or Fusion locals.
4. **Cohesion pass** at the end (one shared LUT at low key gain), then a **finishing vignette**.
5. **Sheet after every round:** a numbered before/after contact sheet with measured black level, mean luma, saturation and warmth per clip. the user reads the sheet and flags exceptions.

## Phone and action-cam footage
- Order of work: soften -> exposure -> white balance -> contrast (pivot low, roll off highs) -> look LUT **at 30-65 %** -> halation or radial edge blur -> light sharpen -> grain.
- **Soften first** (mid/detail about -50, or transcode's `soften`), sharpen a little at the very end. This removes more "phone" than any LUT.
- **Brightness follows the feeling; there is no target number.** Dark is fine when the scene asks for it and wrong as a blanket setting over a whole film. Watch for haze when lifting shadows.
- Colour is planned at the shoot: an orange or red object in a green or blue place. A LUT can't add it.

## Contrast: anchor the S-curve on middle grey
Principle: **pin middle grey first, then bend the curve around it.** Contrast then changes the shadows and highlights without also changing the exposure, and the same steps repeat on every shot. Learned from a reel by david_foxprod. Curve effect tested on our footage (below); finding the spike with the HDR wheels in our own Resolve is still untested.

Steps on the Color page:
1. HDR wheels: Global Sat 0, then Contrast 0 (leave Pivot at 0). The picture goes flat grey, as expected.
2. Curves > Custom, `...` menu > Histograms > Output. The single spike is middle grey.
3. Alt-click (Option on Mac) the curve exactly on the spike to add a point.
4. Reset the HDR wheels. The point stays.
5. `...` menu > Editable Splines. Shape the S with the handles and leave the grey point where it is. In the reel the ends also move: black slightly up, white pulled down, for a soft toe and shoulder.

**What the reel leaves out (measured from its frames):** the spike is not the average of the shot. Contrast 0 collapses everything onto the HDR pivot, which is 18 % grey in the working colour space, so it is the same for every clip. His spike is at 0.336 of the graph width, exactly DaVinci Intermediate's middle grey. Find it once per colour space, then reuse it:
| curve node works in | middle grey (0-1) |
|---|---|
| DaVinci Intermediate | 0.336 |
| ACEScct | 0.414 |
| S-Log3 | 0.411 |
| **Rec.709 (Scene)** | 0.409 |
| Rec.709, gamma 2.4 | 0.489 |
| Rec.709, gamma 2.2 | 0.459 |

Only the first was seen in a picture; the others are calculated from the transfer curves. For any other log, use the steps above to find it, with the clip's or timeline's colour space set correctly (the HDR wheels depend on it).

- It anchors exposure, it doesn't judge it: **balance the shot first**. On a deliberately dark scene the subject may sit far below middle grey, so check that the S isn't just crushing it. The feeling still decides how much contrast.
- In our own code and LUTs the same rule means: contrast pivot = middle grey of the space. `looks.py` pivots at 0.45, close to the gamma 2.2 value. A low pivot is a different choice: tones above the pivot get lifted and tones below get pushed down, so a lower pivot keeps a dark picture more open. Middle grey is the neutral start; move it on purpose.

**Tested 2026-12-25** (the same S at three settings: none, pinned on 0.409, pinned by eye at 0.52). Night frames rendered in Resolve on a copy of the final timeline, day frames in ffmpeg.
- Day shots already exposed near middle grey: the median held (0.426 -> 0.428, 0.438 -> 0.445) while contrast rose; pinned by eye they fell to 0.394 and 0.410. The gap between the two is small, about 0.03.
- Night and dark shots went darker either way (medians 0.20 -> 0.16, blacks under 0.05 grew from 32 % to 41 % of the frame). The pin does not protect a scene that lives below grey: pin lower, or bend only the top half.
- Most of the visible change is the S itself. The pin mainly buys consistency between shots.

## Who moves the sliders
Opacity as look strength (`strength.lua`) covers most shots. For complex grades it would take too many stacked layers: don't build them. Tell the user which control to move and in which direction.

## Tricks from the practice rounds

- True blacks with neutral-cool shadows; `sky_protect` stops warm highlights over blue from reading green when a blue sky is wanted.
- "silver" for overcast shots: low contrast, sat 0.8, `toe` opens the deep shadows.
- Burned or blown skies: lower knee (0.68-0.74) and sky_lum. Red ears or skin: pull warm_sat on that clip only.
- Going bold (`palette.py`): `wash` drenches the frame in one family while the lead colour survives (red tail lights in ochre dust worked; yellow visor in teal did not). `white` pulls a blank sky or snow down so it can hold colour. `haze` needs dark, contrasty ground under it, else it looks like flat paint.

## looks.py model (Rec.709 0..1 numpy)
`grade(c, p)` = optional toe -> HSV hue-band moves (green, sky_hi/sky_lo split so a blue poncho isn't treated as sky, warm) -> sat per band -> sky darkening -> subtractive density -> tone curve (contrast around a 0.45 pivot, black/white) -> soft knee shoulder -> split tone (shadow RGB, highlight RGB, with sky_protect). 33-point cube bake. `halation()` and `blur()` give stills previews. `load_cube`/`apply_cube` preview third-party LUTs on sheets.

## Fusion locals (`fx.lua`)
```lua
local FX = dofile("<projects>/<film>/fx.lua")
local it = rp.timeline():GetItemListInTrack("video",1)[17]
local comp, mi, mo = FX.start(it)
local last = FX.grade(comp, mi, "Sky_Grad", {gain={0.95,0.97,1.02}, mask={type="Rectangle", cx=0.5, cy=0.85, w=1.2, h=0.5, soft=0.25}})
last = FX.grade(comp, last, "Subject_Pop", {gamma=1.06, sat=1.08, mask={type="Ellipse", cx=0.5, cy=0.45, w=0.3, h=0.5, soft=0.2}, x=8})
mo:ConnectInput("Input", last)
-- next run_lua call: FX.refresh(it, "Subject_Pop")
```
- Mask coords: centre (0..1), y=1 is the top. `invert=true` for vignettes.
- Recipes used: `Top_Light`, `Sky_Grad`, `Mountain_Warm`, `Punch` (BC sat/contrast), `Wall_Recede` + `Dogs_Pop`, `Warm_Water` + `Glint_Key/Glint_Desat`, `Calm` (a Merge whose Blend fades the over-correction back; 0.5 was right), the soften chain (`Soft_Blur` XBlurSize 1.6 -> Merge `Soften` blend 0.7 -> negative clarity) for harsh ultrawide shots.
- Finishing: `Vignette` = inverted ellipse, gain 0.78 (skip on shots that already frame themselves); `Ground_Grad` = bottom rectangle, gain 0.82, on shots with bright foreground. Present the per-clip plan as a sheet (oval / bottom / both / none). The user then adjusts the list.
- Fusion sits **under** the Color-page LUT, so moves get amplified by the look. Keep them small. If a "fake" effect (painted sun) fights the shot, set PassThrough, then delete it once the user agrees.

## Halation (`halation.lua`)
`build(comp, input, {blend=0.5, mist=0.08, low=0.6, spread=20})`: highlight key -> blur -> subtract the key (keeps only the spill) -> clamp -> red-orange tint -> Screen merge, plus a wide neutral mist. Use it on backlit, flare and golden-hour shots. Keep it subtle. Call `refresh(item)` in a separate call.

## Stabilise
`item:Stabilize()` (300 s timeout). Re-run it after any re-append (ripple).

## Comparison sheets
- **The original is always on the sheet**, next to every version being judged.
- Grab with resolve-pilot `timeline_frames` (graded) or ffmpeg from media (ungraded).
- Stitch with ffmpeg `hstack`/`vstack`/`tile`, label each cell with drawtext (number + short name). Avoid `:` in label text.
- Measure per clip: p1 (black), p50 (mid), mean sat, R-B warmth. Report numbers next to the picture, but let the user's eye win.
