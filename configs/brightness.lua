-- Applies only to the internal 16-level ACPI backlight.
local function light(keys, label, action)
  o.rebind(keys, label, '"$HOME/.local/bin/air2012-light" ' .. action,
    { locked = true, repeating = true })
end
for _, prefix in ipairs({ "", "ALT + " }) do
  light(prefix .. "XF86MonBrightnessUp", "Panel brighter", "up")
  light(prefix .. "XF86MonBrightnessDown", "Panel dimmer", "down")
end
light("SHIFT + XF86MonBrightnessUp", "Panel maximum", "max")
light("SHIFT + XF86MonBrightnessDown", "Panel minimum", "min")
