-- Film halation + mist for a clip's Fusion comp (Resolve Free). dofile() this, then call
--   build(comp, input_tool, {blend=0.5, mist=0.08, low=0.6, spread=20})
-- It returns the last tool; connect MediaOut1 to it. Tool names are fixed, so re-running updates in place.
--   Halation: highlights blurred, minus the highlights themselves (only the spill past bright edges),
--   clamped, tinted red-orange, screened back.  Mist: a wide neutral glow off the brights.
local M = {}

function M.build(comp, input, p)
  p = p or {}
  local function add(id, name, x, y)
    local t = comp:FindTool(name) or comp:AddTool(id, x, y)
    t:SetAttrs({TOOLS_Name = name})
    return t
  end
  local key = add("BrightnessContrast", "Halation_Key", 4, -3)
  key:ConnectInput("Input", input); key:SetInput("Low", p.low or 0.6); key:SetInput("High", 1.0)
  local hb = add("Blur", "Halation_Spread", 5, -3)
  hb:ConnectInput("Input", key); hb:SetInput("XBlurSize", p.spread or 20)
  local edge = add("Merge", "Halation_Edge", 6, -3)
  edge:ConnectInput("Background", hb); edge:ConnectInput("Foreground", key); edge:SetInput("ApplyMode", "Subtract")
  local cl = add("BrightnessContrast", "Halation_Clamp", 7, -3)
  cl:ConnectInput("Input", edge); cl:SetInput("ClipBlack", 1); cl:SetInput("ClipWhite", 1)
  local tint = add("ColorGain", "Halation_Tint", 8, -3)
  tint:ConnectInput("Input", cl)
  tint:SetInput("GainRed", 1.2); tint:SetInput("GainGreen", 0.38); tint:SetInput("GainBlue", 0.10)
  local m1 = add("Merge", "Halation", 8, -1)
  m1:ConnectInput("Background", input); m1:ConnectInput("Foreground", tint)
  m1:SetInput("ApplyMode", "Screen"); m1:SetInput("Blend", p.blend or 0.5)
  local mk = add("BrightnessContrast", "Mist_Key", 4, 1)
  mk:ConnectInput("Input", input); mk:SetInput("Low", 0.45); mk:SetInput("High", 1.0)
  local mb = add("Blur", "Mist_Spread", 5, 1)
  mb:ConnectInput("Input", mk); mb:SetInput("XBlurSize", 90)
  local m2 = add("Merge", "Mist", 9, -1)
  m2:ConnectInput("Background", m1); m2:ConnectInput("Foreground", mb)
  m2:SetInput("ApplyMode", "Screen"); m2:SetInput("Blend", p.mist or 0.08)
  return m2
end

-- Resolve caches the clip's render. Call this in a separate request after building: it nudges an input
-- and toggles the clip, which makes the next render pick up the Fusion changes.
function M.refresh(item)
  local m = item:GetFusionCompByIndex(1):FindTool("Mist")
  if m then local b = m:GetInput("Blend"); m:SetInput("Blend", b + 0.001); m:SetInput("Blend", b) end
  item:SetClipEnabled(false); item:SetClipEnabled(true)
end

return M
