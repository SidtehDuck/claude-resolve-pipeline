-- Look strength as a real slider, in Resolve Free, scriptable AND draggable by hand.
-- The API can't set a node's Key Output Gain. It can set a clip's Opacity. So the look lives on a second copy of each clip,
-- stacked on its own track; Opacity (Inspector > Composite) = look strength. Same maths as key gain when the look is the last node:
-- result = (1-k) * balanced + k * look(balanced).
-- dofile() this in run_lua, then:
--   ST.stack{lut="Ladakh/ride.cube", node=2, k=0.6, ks={[3]=0.4}, from=1, to=2}   build (V1 must be graded/balanced already; copies carry that grade)
--   ST.set({[3]=0.55, [7]=0.3}, 2)     change strengths by clip number
--   ST.read(2)                          strengths as they stand, including the ones the user dragged: read this BEFORE any new pass and keep his values
-- Clips must run at the timeline's frame rate (transcode.py output does). endFrame is exclusive (measured on Resolve 21.0.4 Free).
-- STATUS 2026-12-22: logic tested against a mock, NOT yet in a live Resolve. First run: try it on a duplicate timeline.
-- `node` must already exist on the V1 clips (a spare last node, e.g. from the user's PowerGrade): the API can't add nodes.
ST = {}
local function items(track) return rp.timeline():GetItemListInTrack("video", track) or {} end

function ST.stack(p)
  local tl, from, to = rp.timeline(), p.from or 1, p.to or 2
  while tl:GetTrackCount("video") < to do tl:AddTrack("video") end
  if #items(to) > 0 then return {error = "track V" .. to .. " is not empty: nothing done"} end
  local src, clips = items(from), {}
  for i, it in ipairs(src) do
    local n = it:GetNodeGraph():GetNumNodes()
    if n < p.node then return {error = "clip " .. i .. " has only " .. n .. " nodes, needs " .. p.node .. ": nothing done"} end
    local s = it:GetSourceStartFrame()
    clips[i] = {mediaPoolItem = it:GetMediaPoolItem(), startFrame = s, endFrame = s + it:GetDuration(), mediaType = 1, trackIndex = to, recordFrame = it:GetStart()}
  end
  local new, bad = rp.project():GetMediaPool():AppendToTimeline(clips), {}
  if not new or #new ~= #src then return {error = "Resolve appended " .. (new and #new or 0) .. " of " .. #src .. " clips"} end
  tl:SetTrackName("video", to, "LOOK (opacity = strength)")
  for i, it in ipairs(items(to)) do
    local a = src[i]
    if it:GetStart() ~= a:GetStart() or it:GetDuration() ~= a:GetDuration() then bad[#bad + 1] = "clip " .. i .. " landed wrong"
    else
      for _, k in ipairs({"Pan", "Tilt", "ZoomX", "ZoomY", "RotationAngle", "FlipX", "FlipY", "CropLeft", "CropRight", "CropTop", "CropBottom"}) do it:SetProperty(k, a:GetProperty(k)) end
      if not a:CopyGrades({it}) then bad[#bad + 1] = "clip " .. i .. " grade not copied" end
      if not it:GetNodeGraph():SetLUT(p.node, p.lut) then bad[#bad + 1] = "clip " .. i .. " LUT refused" end
      it:SetProperty("Opacity", 100 * ((p.ks or {})[i] or p.k or 0.6))
    end
  end
  return {clips = #src, problems = bad}
end

function ST.set(ks, track)
  local it, n = items(track or 2), 0
  for i, k in pairs(ks) do if it[i] and it[i]:SetProperty("Opacity", 100 * k) then n = n + 1 end end
  return {set = n}
end

function ST.read(track)
  local out = {}
  for i, it in ipairs(items(track or 2)) do out[i] = {clip = it:GetName(), k = it:GetProperty("Opacity") / 100} end
  return out
end
return ST
