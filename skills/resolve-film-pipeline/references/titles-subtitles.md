# Titles, credits and subtitles as alpha overlays

Resolve Free's Text+ and subtitle styling can't be scripted (no styling via the API). Render overlays with ffmpeg drawtext into **ProRes 4444 with alpha** and place them on upper video tracks (V3 titles, V4 subtitles) with `append_clips` at the right record frame.

## Encoding
```
-c:v prores_ks -profile:v 4444 -pix_fmt yuva444p10le -alpha_bits 16
```
- Transparent background: `color=c=black:s=1920x1080:r=24:d=DUR,format=rgba,colorchannelmixer=aa=0`.
- For a fade to black under end credits, use `fade=t=in:st=T:d=1.0:alpha=1` on the black base instead. The picture fades out underneath the text.
- Per-element timing via the drawtext `alpha='expr'` and `enable='between(t,a,b)'`:
  - fade: `if(lt(t,t0),0,if(lt(t,t0+fin),(t-t0)/fin,if(lt(t,t1-fout),1,if(lt(t,t1),(t1-t)/fout,0))))`
  - blink: `if(between(t,t0,t1),lt(mod(t-t0,P),P*0.6),0)`. A slow blink (P = 1.3 s) looks calmer.
- Preview by compositing the overlay on real grabbed frames before placing it in the timeline.

## LIFE design (reusable "game screen" bookends)
- Palette: everything in pale yellow **#F3E6B0**: one colour for titles, small text, credits and subs.
- Opening, on the opening chime: "LIFE" in Press Start 2P at 150 px, y=h*0.40, plus a blinking "press start." at 24 px.
- Ending, on the closing chime: "CONTINUE?" at 92 px, "yes        no" with a blinking ">" cursor. The picture fades to black from +1.25 s. Then the credit cards, EB Garamond (italic role 40 px @0.8 alpha + handle 64 px): "narration & music / @someone", "shot & edited by / @you".
- Show the title options as a labelled sheet first (W_title_options).

## Subtitles (burned)
- `subtitles.py SRT OUT.mov DUR`: Helvetica Neue Medium 40 px, #F3E6B0, each line centred, a bottom margin of 96 px, a soft dark glow (the same text in black@0.75, boxblur 6, under the text) instead of a box. 0.12 s fades. It takes about 4.5 min for 26 cues over 130 s.
- Show style options as a sheet first (X_subtitle_styles): serif (EB Garamond) vs Helvetica Neue, glow vs box.
- Keep the SRT: upload it to YouTube as CC even though the subtitles are burned in. Disable Resolve's own subtitle track.
- When timing changes (a ripple), shift the SRT/ASS by the same frames and re-render.

## Fonts
- Free display fonts in `~/.local/share/fonts/<film>/` (Press Start 2P, Silkscreen, VT323, EB Garamond). **Rename** variable-font files with brackets (`EBGaramond[wght].ttf` -> `EBGaramond.ttf`), because ffmpeg's filter parser chokes on `[`.

## drawtext escaping
- Text containing `:` must escape it (`\:`), and `'` breaks quoting (swap in `’`). `%` needs `\%`. See `esc()` in subtitles.py.
- Build filtergraphs in Python (a list joined with commas) rather than zsh one-liners. zsh modifiers (`$5:t`) and quoting bit us twice.
