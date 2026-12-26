# Transitions

## Match cut (line up two shots)
For cuts where a shape, movement or position carries from one shot to the next, or when a match cut jumps. Read [../match-cut/GUIDE.md](../match-cut/GUIDE.md) only then: it solves scale / rotation / position, picks the cut frames, checks motion and draws onion skins. Not for whips; use Whip Shake below.

## Whip Shake (slide + shake + glow)
Rebuilt from a transition in an Instagram reel by jcksn.brela. Every number below was read off the screen, not guessed from the narration.
**Status:** the live Fusion-clip version was tested on three cuts (Left, Right, Up).

Why it works: Resolve's Slide is not a plain push. Both shots get **mirrored edges**, move together and crossfade, so no seam or black ever shows. The shake adds life on both sides of the cut, and the glow pops only on the cut. Without the shake it looks stiff.

### Fast way: our templates (Edit page > Effects)
| template | use |
|---|---|
| Video Transitions > `Whip Shake Left / Right / Up / Down` | drop on a cut, set the length to **30 frames**, centred. Needs 15 spare frames (handles) on both clips |
| Effects > `Whip Shake FX` | cuts without handles: stock Slide at 8 f on the cut, plus a **30 f adjustment clip** centred on it with this effect |

Controls: Shake Strength / Vertical / Rotation / Speed / Randomness, Glow, Glow Blend, Motion Blur, Blur Quality, Shutter Angle.
Timing is relative to the length: at 30 f the slide takes the middle 8 f. A shorter transition squeezes the slide too, so for tight cuts use the FX route.
Blur Quality is 16, not the 4-5 from the reel: low values show stepped ghost copies on a dark subject. Lower it if playback stutters.
Change numbers in `scripts/whip_shake.py`, run it with `--install`, restart Resolve (templates are scanned at launch).

### By hand (the original recipe, 24 fps)
1. **Slide Left** on the cut, **8 frames total, 4 each side** (the reel says only "four"; the tooltip shows 00:08). Easing, Cubic / Cubic. Motion Blur on, Quality 4-5, Shutter 180.
2. **Adjustment clip** above, 15 frames each side of the cut (30 total). Right-click > Open in Fusion Page.
3. Shift+Space > **Camera Shake (CShk)**, the Fusion tool, not the template with the same name. X 0.0, Y 0.2, Rotation 0.3, Randomness 0.5, Overall Strength 1.0, Speed 0.5, Sine, Linear, **Edges: Mirror**.
4. Key Overall Strength: frame 0 = 0, **15 = 1**, 29 = 0. In Spline: zoom to fit, Ctrl+A, `S` to smooth, then drag the handles: the outer ones almost to the middle, the peak ones short (about 2 f). Slow start, sharp peak.
5. Shift+Space > **Glow** after the shake. Fast Gaussian, size 10, **Blend 0.07**. Key Glow: 13 = 0, **15 = 0.5**, 17 = 0.

### When to use it
- Match the slide direction to the movement in the shots (bike goes left, slide left). Works best between two wides with a similar horizon.
- One or two per edit, on a beat or a change of place. It is loud.
- Not for the fouts-style hypercut: that style has no shake and no whip pans.
- Mirrored edges can show a doubled face or bike when the subject sits at the frame edge; try another direction.
- In vertical 9:16, Up / Down travel further than Left / Right, so they feel faster.

### Placing it from a script (what works, what doesn't)
- The API can't add transitions. An OTIO import with `"Transition Type": "Fusion Transition"` puts one on the cut with the right name and length, but it is an **empty shell that renders black**; stock Slide Left does the same. the user has to drag it from the Effects panel.
- **Scripted route to use: a live Fusion clip per cut** (proven 2026-12-26, timeline "Whip Shake LIVE"). Both shots keep moving and every node has normal keyframes:
  1. Overlap the shots for 30 f around the cut: outgoing piece on V1 (15 f of handle past the cut), incoming on V2 (15 f of handle before it).
  2. `tl:CreateFusionClip({v1item, v2item})`: MediaIn1 = outgoing, MediaIn2 = incoming.
  3. Its comp is empty until opened. One clip per call: Edit page + `SetCurrentTimecode` on it, then in a **second** call `OpenPage("fusion")` and `ExportFusionComp`.
  4. `scripts/whip_shake_live.py in.comp out.comp Left|Right|Up|Down`, `ImportFusionComp`, delete the leftover Background1 / Merge1 / Merge2.
- Never use a still for the outgoing shot: the user spotted the freeze before the cut at once ("janky").
- `comp:Paste()` returns false over the bridge.
- Grab frames from the Edit page. On the Cut page they were black.
- Anim Curves run 0..1 over frames 0..N-1, so frame f of 30 sits at f/29. `Vector` has no Scale input: scale the distance curve.
