-- Masked corrections for a clip's Fusion comp (Resolve Free), the Lightroom-style local adjustments.
-- dofile() this, then chain: last = M.grade(comp, last, "Name", {mask=..., gain=..., ...}).
-- Tool names are fixed, so re-running updates in place. Fusion runs before the Color page, so these sit
-- under the LUT: keep moves small.
--   mask = {type="Rectangle"|"Ellipse", cx, cy, w, h, soft, angle, invert}  (y=1 is the top of frame)
--   gain/lift/gamma = {r,g,b} or a number; contrast, sat = numbers (BrightnessContrast)
local M = {}

local function add(comp, id, name, x, y)
  local t = comp:FindTool(name) or comp:AddTool(id, x, y)
  t:SetAttrs({TOOLS_Name = name})
  return t
end

local function rgb(v) if type(v) == "number" then return v, v, v end return v[1], v[2], v[3] end

function M.grade(comp, input, name, p)
  local x = p.x or 6
  local cg = add(comp, "ColorGain", name, x, 0)
  cg:ConnectInput("Input", input)
  if p.gain then local r, g, b = rgb(p.gain); cg:SetInput("GainRed", r); cg:SetInput("GainGreen", g); cg:SetInput("GainBlue", b) end
  if p.lift then local r, g, b = rgb(p.lift); cg:SetInput("LiftRed", r); cg:SetInput("LiftGreen", g); cg:SetInput("LiftBlue", b) end
  if p.gamma then local r, g, b = rgb(p.gamma); cg:SetInput("GammaRed", r); cg:SetInput("GammaGreen", g); cg:SetInput("GammaBlue", b) end
  local last = cg
  if p.contrast or p.sat then
    local bc = add(comp, "BrightnessContrast", name .. "_BC", x, 1)
    bc:ConnectInput("Input", cg)
    if p.contrast then bc:SetInput("Contrast", p.contrast) end
    if p.sat then bc:SetInput("Saturation", p.sat) end
    last = bc
  end
  if p.mask then
    local m = p.mask
    local mk = add(comp, (m.type or "Ellipse") .. "Mask", name .. "_Mask", x, -2)
    mk:SetInput("Center", {m.cx or 0.5, m.cy or 0.5})
    mk:SetInput("Width", m.w or 1); mk:SetInput("Height", m.h or 1)
    mk:SetInput("SoftEdge", m.soft or 0.1)
    if m.angle then mk:SetInput("Angle", m.angle) end
    mk:SetInput("Invert", m.invert and 1 or 0)
    -- the effect mask limits the whole correction to the shape
    for _, t in ipairs({cg, last ~= cg and last or nil}) do t:ConnectInput("EffectMask", mk) end
  end
  return last
end

-- Wire the end of the chain to MediaOut1 and return MediaIn1-based start for convenience.
function M.start(item)
  local comp = item:GetFusionCompCount() > 0 and item:GetFusionCompByIndex(1) or item:AddFusionComp()
  return comp, comp:FindTool("MediaIn1"), comp:FindTool("MediaOut1")
end

-- Resolve caches the clip's render; call in a separate request after building.
function M.refresh(item, toolname)
  local t = item:GetFusionCompByIndex(1):FindTool(toolname)
  if t then local v = t:GetInput("GainRed"); t:SetInput("GainRed", v + 0.001); t:SetInput("GainRed", v) end
  item:SetClipEnabled(false); item:SetClipEnabled(true)
end

return M
