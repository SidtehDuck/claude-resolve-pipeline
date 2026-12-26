---
name: resolve-film-pipeline
description: End-to-end short-film finishing in DaVinci Resolve Free on Linux, driven through the resolve-pilot MCP Lua bridge plus ffmpeg/numpy - cut from an EDL, per-clip balance, looks baked to LUTs, Fusion masks/halation, audio cleanup and mastering, title/subtitle overlays, master render, Instagram/YouTube deliverables, covers and thumbnails. Use when the user starts or continues a video edit (travel film, montage, narrated short), asks to grade, mix, title, subtitle, add a transition (Whip Shake), plan or fix a match cut, export or make covers/thumbnails, or when Resolve misbehaves on KDE (dead keyboard, won't launch, render path errors).
---

# Resolve film pipeline (Free, Linux, resolve-pilot)

Distilled from one real film, "LIFE" (Dec 2026): 31 phone clips, 2:10, narration and piano, delivered as a DNxHR master, Instagram 9:16 and YouTube 4K. Everything below was tested on that project; the details are in the references. It has not been tried on Windows, macOS or Resolve Studio.

## Working with the user (read first)
- **Copy, never move**, anything on external drives. Work in the project folder.
- **Ask before any GUI mouse or keyboard automation**: it moves the real cursor.
- **Make the per-clip calls yourself.** Decide per clip, then show ONE labelled sheet (numbered cells, before and after) and let the user flag exceptions.
- **Respect manual work.** If the user graded a shot by hand and likes it, don't "fix" it from meter readings. Offer, don't push.
- **When the user gives a value with a UI meaning, keep the UI control.** "That LUT at 25%" can mean the node's Key Output Gain at 0.25, not a LUT baked at 25%. If the API can't set that control, apply the full effect and say exactly which slider to set.
- **Never cut content words.** Listen-check or transcribe-check speech after any narration edit.
- Keep versioned backups before big changes, and never delete the last good version.
- Save the Resolve project after every batch of changes (`resolve:GetProjectManager():SaveProject()`).

## Project layout (convention)
```
<projects>/<film>/
  raw/            disposable copies of source clips (originals stay on the external drive)
  edl.json        SOURCE OF TRUTH: [[clip, src_in_s, start_frame, end_frame, rationale], ...] @24fps
  media/          DNxHR HQX 1080p transcodes with 2 s handles (transcode.py)
  plan_clips.json resolve-pilot create_plan input (written by transcode.py)
  balance.json / balance_cdl.lua   per-clip CDL (balance.py)
  looks.py, looks/                 numpy looks -> .cube + labelled comparison sheets
  fx.lua, halation.lua             Fusion helpers (dofile from run_lua)
  narration*.wav, music*.wav       stems; mix*.wav masters
  titles/                          ProRes 4444 alpha overlays (titles.py, subtitles.py)
  renders/                         master, platform encodes, covers, thumbnail
```

## Pipeline
0. **Picking up a hypercut?** If the project has `resolve/HANDOFF.md` (from the `hypercut` skill), read it, run its `import_resolve.py` (timeline, stems, markers), then rebuild its effects natively per hypercut `references/resolve-handoff.md` and continue from step 4 (Grade). Don't re-cut: the timeline is frame-exact to the agreed preview.
1. **Setup Resolve** - launch (on KDE Wayland with the keyboard fix in linux-kde.md), the user clicks Workspace > Scripts > ResolvePilotBridge, call `resolve_pilot_status`. Problems: [references/linux-kde.md](references/linux-kde.md).
2. **Ingest** - copy selects to `raw/`; phones mix HDR10 PQ and SDR in one trip. `scripts/transcode.py` (rewritten 2026-12-22) handles it: HDR through a film shoulder that keeps skies and fire, phone crunch softened, even frame cadence, 2 s handles, per-clip `ev` / `speed` / `crop`. Decide the timeline fps first: 24 for scenery with music or narration (30p then plays at 80 %), 30 when people talk or walk in sync sound. VP9/Opus/AAC web media: transcode to DNxHR + PCM (Resolve Free on Linux can't decode AAC).
3. **Cut** - shot per narration line. Transcribe (resolve-pilot `transcribe_audio`), build `edl.json`, `create_plan` -> `render_preview` -> `export_fcpxml` -> `import_timeline`. After that, edit the live timeline, not new imports. Ripple workaround: [references/resolve-lua-api.md](references/resolve-lua-api.md#ripple).
4. **Grade** - name each scene's feeling first, it sets brightness and palette (`palette.py`). Then node layout + balance + look LUT + Fusion locals + finishing vignette. Start from `looks2.py` (`ride`, `night`, `ember2`); run `lutcheck.py` on any LUT before it goes on a film. Contrast by hand: pin middle grey on the curve first, then shape the S (grading.md "Contrast"). [references/grading.md](references/grading.md).
   Transitions: `Whip Shake` (slide + shake + glow, one drop on the Edit page), and when to use it: [references/transitions.md](references/transitions.md).
5. **Audio** - stem split, breath gaps, de-noise stretches, mix/master to -14 LUFS / -1 dBTP. [references/audio.md](references/audio.md).
6. **Titles & subtitles** - ffmpeg drawtext -> ProRes 4444 alpha overlays on V3/V4; subtitles burned the same way (the API can't style Resolve subtitles). [references/titles-subtitles.md](references/titles-subtitles.md).
   Sound design: [references/audio.md](references/audio.md#sound-design).
7. **Deliver** - Resolve renders the DNxHR master (into a Media Storage path), then ffmpeg makes every platform file with the mastered WAV muxed directly. Covers and thumbnails come from the master. [references/delivery.md](references/delivery.md).

For match cuts, see [claude-match-cut-transitions](https://github.com/cbevss/claude-match-cut-transitions).

## Top gotchas (each one cost real time)
- **Judder.** 30p clips dropped on a 24p timeline lose every 5th frame. 60 % of LIFE's moving shots stutter because of it. Always go through `transcode.py`, never import phone clips straight into a 24p timeline.
- Keys dead in Resolve and even Alt+Tab dies -> KDE Global Menu bug. Use the launcher; see linux-kde.md.
- Resolve won't open after boot -> KDE session restore started a hung copy. Kill it by PID, relaunch.
- `SetLUT` reads only `/opt/resolve/LUT/...` (root-owned) with paths relative to it, after `project:RefreshLUTList()`. The user LUT folder is ignored.
- Free can't add nodes via API. Add them once in the UI on one clip, then `CopyGrades` to all clips and re-apply each clip's own CDL.
- `SetCDL` needs `NodeIndex` as a string and must target the right node. Check `GetNumNodes()`, because some clips grow extra nodes (clip 12 had 7), so "node 3" isn't the same node everywhere.
- No `GetNodeEnabled`. Key Output Gain and subtitle styling are not settable through the API (use `strength.lua` for look strength).
- `timeline_frames` serves stale frames after Fusion edits. Refresh (nudge an input, toggle the clip off/on) in a **separate** run_lua call. Check pixel diffs before claiming "no visible change".
- Fusion runs **before** the Color page: Fusion corrections sit under the look LUT, so keep moves small.
- Render target must be a Media Storage location (e.g. `~/Videos/...`), else "Render Path Inaccessible". Copy the file to the project afterwards.
- Resolve's rendered audio came out -3 dB (pan law). Mux the mastered WAV in ffmpeg instead of trusting Resolve's audio.
- Bridge idles out (install with 8 h timeout). A stale heartbeat usually means a modal dialog is open.
- Shell: zsh eats `$var:t`-style suffixes (use `${var}` or Python); `[wght]` in font filenames and `:` in drawtext text break filtergraphs; `color=` sources are infinite (`-frames:v 1` for stills); `pkill -f` can kill your own shell (use `pkill -x` or a PID). The system python lacks PIL: use numpy + ffmpeg pipes, or a venv.

## Scripts (copy into the project, then edit the constants at the top)
| script | does |
|---|---|
| `transcode.py` | edl.json -> media/NN_clip.mov DNxHR HQX: HDR film shoulder, soften, even cadence, reframing, handles, plan_clips.json (copy `hdr_lut.py` with it) |
| `hdr_lut.py` | HDR10 PQ -> Rec.709 film-shoulder .cube with exposure in scene light (used by transcode.py) |
| `looks2.py` | second-generation looks in OKLab: `ride`, `night`, `ember2`; `cube NAME OUT.cube [strength]` |
| `palette.py` | feeling-first grade per shot: palette by subtraction, tapered tint, directional light, soft light pools (`light` sheet); 30/60/100 % sheet, cube export (colour only) |
| `masks.py` | selective grading on stills: click-to-select (SAM 2.1), depth, colour and shape masks, layers in node order, sheet with the masks shown. Also `aerial()` / `spread()` (distance haze by depth) `soften()` (phone sharpening), `skin()` (faces), `even_light()` (harsh sun), `night_clean()` and `lamps()` (night). Keep the subject in the scene's light and palette, or it looks pasted on. No tracking |
| `lutcheck.py` | is a LUT safe: banding, tone reversals, crushed blacks, skin shift |
| `strength.lua` | look strength as a real slider: look on a stacked copy, Opacity = strength; `ST.stack / set / read`. Read the user's values back before any new pass. Not yet run in live Resolve |
| `balance.py` | per-clip auto exposure/WB/black floor as CDL -> balance.json |
| `looks.py` | parametric looks (atmos3, silver, ember...), `.cube` bake, compare sheets, halation preview |
| `fx.lua` | `FX.grade(comp, input, name, {gain,lift,gamma,contrast,sat,mask})`, masked local corrections |
| `halation.lua` | film halation + mist chain, `build()` / `refresh()` |
| `whip_shake.py` | writes the Whip Shake transition and effect templates to `fusion/`; `--install` puts them in Resolve |
| `whip_shake_live.py` | Whip Shake as separate Fusion nodes with normal keyframes, for a Fusion clip of two overlapping shots |
| `breath.py` | open a pause in narration, rubberband-stretch music to stay in sync |
| `declean.py` | HPSS de-noise stretches of a music stem (water, chatter) |
| `master.py` | two-pass loudnorm to -14 LUFS / -1 dBTP, optional silence cut |
| `titles.py` | game-style title/end cards + credits as ProRes 4444 alpha |
| `subtitles.py` | burned subtitle overlay from SRT with soft glow |
| `deliver.sh` | master -> Instagram 9:16 tilt + YouTube 4K |
| `cover.py` | 4:5 cover, 9:16 cover (safe 4:5 band), YouTube thumbnail |
