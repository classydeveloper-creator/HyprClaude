## What this does

<!-- One or two sentences. What problem does it fix or what does it add? -->

## Why

<!-- Why this approach? Skip if it's an obvious bug fix. -->

## Checklist
- [ ] Pure Lua only - no new languages, no Rust
- [ ] Tested in an actual Hyprland session (not just read through)
- [ ] LuaLS annotations (`---@param`, `---@return`, etc.) kept consistent with the surrounding code
- [ ] No breaking changes to the config table (`claude.*` options) without calling it out below
- [ ] No `_G`, no global state
- [ ] Short comments explain *why*, not *what*

## Breaking changes
<!-- None, or list them. -->

## Notes
<!-- Anything a reviewer should know: tradeoffs, things you skipped, open questions. -->