# Resolve Free Lua API via resolve-pilot's bridge: what works

Tested on Resolve 21.0.4 Free, Linux, bridge channel. In `run_lua`, the bridge gives you `resolve`, the helpers `rp.project()` / `rp.timeline()`, and `args` (the JSON you pass in). Return a table and you get JSON back. `dofile("/abs/path.lua")` loads helpers from the project.

## Bridge behaviour
- the user starts it each session: **Workspace > Scripts > ResolvePilotBridge**. Install it with `setup_bridge(action='install')` and a long idle timeout (8 h). The default 1 h idle-out bit us twice.
- "Heartbeat is N s old": Resolve is busy or a **modal dialog** is open. Ask the user to close it and restart the bridge.
- After a crash or relaunch the bridge is gone. Check `resolve_pilot_status`, and meanwhile read project state from disk.
- The bridge's parser rejects some Lua idioms. `local g = it.GetNodeGraph and it:GetNodeGraph()` failed, so call methods directly and test for existence with `it.Method ~= nil` in a separate expression.
- Long operations (Stabilize, many Fusion edits) need `timeout_seconds: 300`.

## Works
| call | notes |
|---|---|
| `tl:GetItemListInTrack("video", n)` | index = clip slot; `it:GetName()`, `GetStart()`, `GetEnd()`, `GetDuration()`, `GetLeftOffset()`, `GetMediaPoolItem():GetClipProperty("File Path")` |
| `it:SetCDL({NodeIndex="1", Slope="r g b", Offset="r g b", Power="r g b", Saturation="1"})` | all values are **strings**; returns bool |
| `it:GetNodeGraph()` -> `g:GetNumNodes()`, `g:SetLUT(n, "Folder/x.cube")`, `g:GetLUT(n)`, `g:SetNodeEnabled(n, bool)`, `g:SetNodeLabel(n, "Look")`, `g:GetNodeLabel(n)` | `SetLUT(n, "")` clears a LUT |
| `project:RefreshLUTList()` | call before SetLUT with a newly added .cube |
| `src:CopyGrades({targets...})` | copies the full node structure (node count too) |
| `it:AddFusionComp()`, `GetFusionCompCount()`, `GetFusionCompByIndex(1)`, `ExportFusionComp(path, 1)`, `ImportFusionComp(path)` | Fusion works in Free |
| `comp:AddTool(id, x, y)`, `FindTool(name)`, `t:SetAttrs({TOOLS_Name=...})`, `SetInput`, `GetInput`, `ConnectInput`, `GetToolList(false)`, `t:Delete()`, `comp:Lock()/Unlock()` | fixed tool names make scripts idempotent |
| `t:SetAttrs({TOOLS_PassThrough=true})` | bypass a Fusion tool without deleting it |
| `it:SetClipEnabled(bool)` | also used to force a re-render |
| `it:Stabilize()` | works in Free; slow, so use a 300 s timeout; re-run after re-appending a clip |
| `resolve:OpenPage("color")`, `resolve:GetProjectManager():SaveProject()` | |
| `queue_render` tool | codec names come from `available_codecs`; 10-bit HQX is `DNxHRHQX_10` |

## Doesn't work / not exposed
- `g:GetNodeEnabled` doesn't exist. Track enabled state yourself.
- **Key Output Gain** (node key mixer) is not settable. For partial-strength LUTs either the user drags the slider, or you blend inside the LUT bake. Ask which the user wants (see SKILL.md: "25%" meant the slider).
- The timeline-level node graph "Add Node" is disabled in Free, and the API can't append nodes. **Workaround:** the user adds N nodes on clip 1 in the UI once, then `items[1]:CopyGrades(rest)`, then re-apply each clip's own node-1 CDL (CopyGrades overwrites it).
- Subtitle track item styling (font, colour, size) is not readable or writable (`GetProperty` only returns transform keys). Burn subtitles as an overlay instead.
- SetLUT ignores the per-user LUT folder (`~/.local/share/DaVinciResolve/LUT`). It reads `/opt/resolve/LUT` (root). Have the user run `sudo mkdir -p /opt/resolve/LUT/<Film> && sudo chown $USER /opt/resolve/LUT/<Film>` once, copy the cubes in, then `RefreshLUTList()` and pass paths like `"<Film>/Atmos3.cube"`.
- No ripple delete or insert. See below.

## Stale frames
`timeline_frames` and grabs can return the **cached** render after Fusion or grade changes (pixel-identical "after" frames). Fix:
1. Make the edits in one `run_lua` call.
2. In a **separate** call: nudge an input (`SetInput(x, v+0.001)` then `SetInput(x, v)`) and toggle `SetClipEnabled(false)` then `true`. `fx.lua` `M.refresh(item, tool)` and `halation.lua` `M.refresh(item)` do this.
3. Grab again and measure the difference (PSNR or mean abs diff) before reporting "no change". A zero diff on a clip once meant node 03 wasn't the node I thought (that clip had 7 nodes).

Also: if the user is scrubbing the timeline while you grab, frames can catch them mid-edit.

## Ripple workaround (insert time, e.g. +19 frames after slot 13) {#ripple}
1. Export the Fusion comps of every affected clip (`ExportFusionComp(dir.."slotN.comp", 1)`) and log name/path/start/duration/left offset for each.
2. Copy the affected clips to a temp track (V3) via `append_clips` at their current record frames, then `CopyGrades` V1[i] -> V3[k], checking the names match.
3. `remove_clips` the originals on V1.
4. `append_clips` the same source ranges at the new record frames (source seconds, frame-exact). Verify the clips are contiguous and the film ends at the expected frame.
5. `CopyGrades` V3[k] -> V1[i], `ImportFusionComp` each saved comp, re-run `Stabilize()` where needed.
6. Delete the V3 temp copies, refresh the Fusion clips, save, grab frames across the shifted half.
Keep audio in step: stems shifted by exactly the same whole frames (see audio.md `breath.py`). Shift the EDL and SRT/ASS too, and keep backups (`*_prebreath`).

## Swapping a clip (keep the slot's grade)
`ExportFusionComp` the old clip -> remove it -> append the new source at the same start and duration -> `CopyGrades` from a neighbour with the same node structure -> re-apply this clip's own CDLs (node 1 balance, node 3 lift) -> import the comp if it still makes sense. Measure balance for the new source with `balance.py`.

## Useful one-liners
```lua
-- node map of a clip
local g=rp.timeline():GetItemListInTrack("video",1)[12]:GetNodeGraph(); local r={}
for n=1,g:GetNumNodes() do r[#r+1]=n.."="..tostring(g:GetNodeLabel(n)).."|"..tostring(g:GetLUT(n)) end; return r

-- shadow-lift CDL on node 3 for all clips, with per-clip overrides
local items=rp.timeline():GetItemListInTrack("video",1); local custom={[1]=0.88,[9]=0.86}
for i,it in ipairs(items) do local p=custom[i] or 0.93
  it:SetCDL({NodeIndex="3",Slope="1 1 1",Offset="0.004 0.004 0.006",Power=string.format("%.3f %.3f %.3f",p,p,p),Saturation="1"}) end
resolve:GetProjectManager():SaveProject()
```
