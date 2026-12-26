# Audio: stems, timing edits, cleanup, mastering

## Stems
- Reference mix (narration + music) -> Demucs split -> `narration.wav` (vocals) and `piano.wav` (everything else). Put them on separate tracks (A3 narration, A4 music) and mute the original clip audio.
- Get permission for narration and music that isn't yours before release.
- Transcription: resolve-pilot `transcribe_audio` (faster-whisper). It once failed with `open() got an unexpected keyword argument 'metadata_errors'`, a PyAV incompatibility. Pin `av==15.1.0` in the server venv, then restart the MCP server.

## Opening a pause (`breath.py`)
Narrative breathing room without cutting words:
- GAP is a whole number of timeline frames (19/24 s), so picture and audio move by the same amount.
- Narration: stretch the existing pause's room tone (rubberband, 50 ms context, 10 ms sin^2 crossfades). It never drops to digital silence.
- Music: rubberband-stretch the surrounding ~8 s by the same GAP (`tempo=1/factor:transients=smooth:window=long`). It reads as rubato, and everything after stays in sync.
- Then ripple the picture (resolve-lua-api.md#ripple) and shift the SRT/ASS and EDL.
- A plain silent gap also works, with the music playing on.

## Cleaning stray sounds out of a music stem (`declean.py`)
Demucs leaves water, crowd chatter and the like in the "other" stem. HPSS mask (median over time = tonal, median over frequency = noise), `mask = h^4/(h^4+(1.5p)^4)`, applied only over listed ranges with 1 s context and 0.25 s crossfades:
`declean.py piano_v2.wav piano_v3.wav 10.3-15.7 35.8-39.7`
**Never run speech through a gate or denoiser to kill chatter.** We tried, and it ate the narrator's words. Fix chatter in the music stem only, or leave it.

## Mix and master (`master.py`)
- Sum the stems at the creator's balance (`amix normalize=0`), trim to the film length.
- Two-pass `loudnorm` I=-14 : TP=-1 : LRA=11 with `linear=true`, 48 kHz 24-bit. Verify with a third measurement pass. Both YouTube and Instagram normalise to around -14.
- Timing edits on the mix: cut silence (e.g. 1.5 s at 119.5-121.0) so the closing chime lands where the end title appears. Then re-time the end-title overlay and the film length.
- Fitting another song: build to a splice point, 2 s qsin crossfade into the song's ending so it lands on the last frame, sidechain-ducked under the voice (`sidechaincompress threshold=0.06 ratio=3 attack=30 release=700`).
- **Resolve's render came out -3 dB (pan law).** For deliverables, mux the mastered WAV directly in ffmpeg (`-map 0:v -map 1:a`, `-af apad -t <film length>`).

## Sync points
Titles land on musical chimes (opening chime at 1.6 s -> "LIFE"; closing chime -> "CONTINUE?"). Find them by listening plus onset detection (`detect_beats` or librosa), then place the overlays to the frame.

## Sound design
- Three stems: music, the clips' own sound (high-pass 130 Hz twice, light denoise, each shot levelled to about -23 to -34 dB RMS against music at -20), and bike sounds you recorded yourself.
- Take the bass out of the music for 1-2 s before a big moment and bring it back on the cut. A pull-away (`launch`) makes a better riser than a synthetic whoosh; stop it 0.1-0.15 s before the hit.
- Accent about a third of the cuts at most. Let one place in the film go nearly quiet.
- Transcribe the clips' own sound first, so nobody's chatter ends up in the mix.
- Claude can't listen: check with spectrograms and levels, and say so. the user's ear decides.
