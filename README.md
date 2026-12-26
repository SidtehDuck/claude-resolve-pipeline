# claude-resolve-pipeline

A skill that lets Claude Code finish short films with you in DaVinci Resolve Free on Linux: cutting, grading, sound, titles and exports. I built it while making [LIFE](https://youtu.be/FWlkz3wH8Po), and most of the fixes in it come from there.

You stay in control of the timeline. Claude does the boring parts and writes into the same Resolve project you have open.

## What's in it
- `transcode.py`: phone clips to DNxHR without the stutter you get from 30 fps on a 24 fps timeline
- Balance, looks as LUTs, halation and masked corrections in Fusion
- **Whip Shake**, a slide, shake and glow transition for Resolve's Edit page
- Narration and music: opening a pause, cleaning, mastering to -14 LUFS
- Titles, burned subtitles, covers, Instagram and YouTube exports
- What the free version on Linux can't do, and the way around it

## Needs
- DaVinci Resolve, the free one is fine. I used it with 21.0.4
- [davinci-resolve-mcp-free](https://github.com/emircbngl/davinci-resolve-mcp-free), which connects Claude to Resolve
- ffmpeg, python3 with numpy, scipy and Pillow. `masks.py` also wants torch

Only used on Arch Linux with KDE. Other systems might work, no idea.

## Install
```sh
git clone https://github.com/SidtehDuck/claude-resolve-pipeline.git
cp -r claude-resolve-pipeline/skills/* ~/.claude/skills/
```

MIT licensed.
